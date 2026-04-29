"""
apps/admin_panel/views.py
All admin panel API views. All require IsAdminUser permission.
"""

import logging
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsAdminUser
from apps.core.responses import success_response
from apps.core.pagination import StandardResultsPagination
from apps.core.utils import get_client_ip
from .analytics import AnalyticsService
from .models import DailySnapshot, PlatformConfig, AdminActionLog
from .serializers import (
    DashboardSummarySerializer,
    DailySnapshotSerializer,
    PlatformConfigSerializer,
    PlatformConfigUpdateSerializer,
    AdminActionLogSerializer,
    AdminUserListSerializer,
    AdminUserDetailSerializer,
    AdminUserStatusSerializer,
    TopFarmerSerializer,
    TopProductSerializer,
)

logger = logging.getLogger("apps.admin_panel")
User = get_user_model()


def _log_admin_action(request, action: str, target_type: str = "", target_id: str = "", details: dict = None):
    AdminActionLog.objects.create(
        admin=request.user,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=details or {},
        ip_address=get_client_ip(request),
    )


# ─── Dashboard ────────────────────────────────────────────────────────────────

class AdminDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Dashboard"])
    def get(self, request):
        days    = int(request.query_params.get("days", 30))
        days    = min(max(days, 7), 365)
        summary = AnalyticsService.get_dashboard_summary(days=days)
        return success_response(data=DashboardSummarySerializer(summary).data)


class AdminKPILiveView(APIView):
    """Real-time KPIs (no snapshot) for the live numbers widget."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Dashboard"])
    def get(self, request):
        from apps.orders.models import Order
        from apps.payments.models import Payment, PaymentStatus
        from apps.logistics.models import Delivery
        from apps.farmers.models import FarmerProfile

        now        = timezone.now()
        today      = now.replace(hour=0, minute=0, second=0, microsecond=0)
        from django.db.models import Sum, Count

        return success_response(data={
            "today_orders":    Order.objects.filter(created_at__gte=today).count(),
            "pending_orders":  Order.objects.filter(status="PENDING").count(),
            "active_deliveries": Delivery.objects.filter(
                status__in=["ASSIGNED", "ACCEPTED", "PICKED_UP", "IN_TRANSIT"]
            ).count(),
            "pending_kyc":     FarmerProfile.all_objects.filter(kyc_status="PENDING").count(),
            "failed_payments_today": Payment.objects.filter(
                created_at__gte=today, status=PaymentStatus.FAILED
            ).count(),
            "online_drivers":  __import__("apps.drivers.models", fromlist=["DriverProfile"]).DriverProfile.objects.filter(
                is_online=True, is_active=True
            ).count(),
        })


# ─── Analytics Charts ─────────────────────────────────────────────────────────

class RevenueChartView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        days = int(request.query_params.get("days", 30))
        from datetime import timedelta
        since = timezone.now().date() - timedelta(days=days)
        snapshots = DailySnapshot.objects.filter(date__gte=since).order_by("date")
        return success_response(data=AnalyticsService._build_chart_data(snapshots))


class TopFarmersView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        days  = int(request.query_params.get("days", 30))
        limit = int(request.query_params.get("limit", 10))
        data  = AnalyticsService.get_top_farmers(days=days, limit=limit)
        return success_response(data=data)


class TopProductsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        days  = int(request.query_params.get("days", 30))
        limit = int(request.query_params.get("limit", 10))
        data  = AnalyticsService.get_top_products(days=days, limit=limit)
        return success_response(data=data)


class UserGrowthView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        days = int(request.query_params.get("days", 30))
        data = AnalyticsService.get_user_growth(days=days)
        # Reformat date fields to strings for JSON
        return success_response(data=[
            {**row, "day": str(row["day"])} for row in data
        ])


class RevenueByProvinceView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        days = int(request.query_params.get("days", 30))
        data = AnalyticsService.get_revenue_by_province(days=days)
        return success_response(data=data)


class KYCPipelineView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        data = AnalyticsService.get_kyc_pipeline()
        return success_response(data=data)


class SnapshotListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Analytics"])
    def get(self, request):
        from datetime import timedelta
        days  = int(request.query_params.get("days", 30))
        since = timezone.now().date() - timedelta(days=days)
        snaps = DailySnapshot.objects.filter(date__gte=since).order_by("-date")
        return success_response(data=DailySnapshotSerializer(snaps, many=True).data)


# ─── User Management ─────────────────────────────────────────────────────────

class AdminUserListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Users"])
    def get(self, request):
        from django.db.models import Q

        role    = request.query_params.get("role")
        search  = request.query_params.get("search")
        active  = request.query_params.get("is_active")

        qs = User.objects.all().order_by("-created_at")
        if role:
            qs = qs.filter(role=role.upper())
        if search:
            qs = qs.filter(
                Q(email__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)
            )
        if active is not None:
            qs = qs.filter(is_active=(active.lower() == "true"))

        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AdminUserListSerializer(page, many=True).data)


class AdminUserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def _get_user(self, user_id: str):
        from apps.core.exceptions import ResourceNotFound
        try:
            return User.objects.get(id=user_id)
        except User.DoesNotExist:
            raise ResourceNotFound("User", user_id)

    @extend_schema(tags=["Admin - Users"])
    def get(self, request, user_id):
        user = self._get_user(str(user_id))
        return success_response(data=AdminUserDetailSerializer(user).data)

    @extend_schema(request=AdminUserStatusSerializer, tags=["Admin - Users"])
    def patch(self, request, user_id):
        user = self._get_user(str(user_id))
        ser  = AdminUserStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        # Prevent admins from deactivating themselves
        if str(user.id) == str(request.user.id) and not ser.validated_data["is_active"]:
            from apps.core.exceptions import BusinessRuleViolation
            raise BusinessRuleViolation("You cannot deactivate your own account.")

        user.is_active = ser.validated_data["is_active"]
        user.save(update_fields=["is_active"])

        action = "ACTIVATE_USER" if user.is_active else "DEACTIVATE_USER"
        _log_admin_action(request, action, "User", str(user.id), {"reason": ser.validated_data.get("reason", "")})

        return success_response(
            data=AdminUserDetailSerializer(user).data,
            message=f"User {'activated' if user.is_active else 'deactivated'}.",
        )


# ─── Platform Config ─────────────────────────────────────────────────────────

class PlatformConfigListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Config"])
    def get(self, request):
        configs = PlatformConfig.objects.all().order_by("key")
        return success_response(data=PlatformConfigSerializer(configs, many=True).data)


class PlatformConfigDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(request=PlatformConfigUpdateSerializer, tags=["Admin - Config"])
    def patch(self, request, key):
        from apps.core.exceptions import ResourceNotFound
        try:
            config = PlatformConfig.objects.get(key=key)
        except PlatformConfig.DoesNotExist:
            raise ResourceNotFound("PlatformConfig", key)

        ser = PlatformConfigUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        old_value      = config.value
        config.value   = ser.validated_data["value"]
        config.updated_by = request.user
        config.save()

        _log_admin_action(
            request, "UPDATE_CONFIG", "PlatformConfig", key,
            {"key": key, "old_value": old_value, "new_value": config.value},
        )

        return success_response(
            data=PlatformConfigSerializer(config).data,
            message=f"Config '{key}' updated.",
        )


class PublicConfigView(APIView):
    """Public endpoint — exposes only configs marked is_public=True."""

    @extend_schema(tags=["Config"])
    def get(self, request):
        configs = PlatformConfig.objects.filter(is_public=True)
        return success_response(data={c.key: c.typed_value() for c in configs})


# ─── Admin Action Log ─────────────────────────────────────────────────────────

class AdminActionLogView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Audit"])
    def get(self, request):
        logs      = AdminActionLog.objects.select_related("admin").order_by("-created_at")
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(logs, request)
        return paginator.get_paginated_response(AdminActionLogSerializer(page, many=True).data)


# ─── Admin Orders (platform-wide, unscoped) ───────────────────────────────────

class AdminOrderListView(APIView):
    """
    Admin view of ALL orders on the platform — not scoped to any farmer.
    Supports filtering by status, search by reference/customer name.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Orders"])
    def get(self, request):
        from apps.orders.models import Order
        from apps.orders.serializers import OrderDetailSerializer
        from django.db.models import Q

        status_filter = request.query_params.get("status")
        search        = request.query_params.get("search")

        qs = (
            Order.objects
            .select_related("customer", "farmer__user", "delivery_address")
            .prefetch_related("items__product")
            .order_by("-created_at")
        )

        if status_filter:
            qs = qs.filter(status=status_filter.upper())
        if search:
            qs = qs.filter(
                Q(reference__icontains=search) |
                Q(customer__first_name__icontains=search) |
                Q(customer__last_name__icontains=search) |
                Q(customer__email__icontains=search) |
                Q(farmer__farm_name__icontains=search)
            )

        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            OrderDetailSerializer(page, many=True).data
        )


class AdminOrderDetailView(APIView):
    """Single order detail for admin — no ownership check."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Orders"])
    def get(self, request, order_id):
        from apps.orders.models import Order
        from apps.orders.serializers import OrderDetailSerializer
        from apps.core.exceptions import ResourceNotFound

        try:
            order = (
                Order.objects
                .select_related("customer", "farmer__user", "delivery_address")
                .prefetch_related("items__product", "status_events")
                .get(id=order_id)
            )
        except Order.DoesNotExist:
            raise ResourceNotFound("Order", str(order_id))

        return success_response(data=OrderDetailSerializer(order).data)
