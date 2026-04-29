"""
apps/drivers/views.py
Driver-facing API views: profile, location, availability, deliveries, earnings.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsDriver, IsAdminUser
from apps.core.responses import success_response, created_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from apps.core.exceptions import ResourceNotFound
from .models import DriverProfile, DriverEarning
from .serializers import (
    DriverProfileSerializer,
    DriverProfileUpdateSerializer,
    DriverAvailabilitySerializer,
    DriverLocationUpdateSerializer,
    DriverEarningSerializer,
)
from apps.logistics.serializers import DeliverySerializer, DeliveryStatusUpdateSerializer
from apps.logistics.services import DeliveryService


def _get_driver(user) -> DriverProfile:
    try:
        return DriverProfile.objects.select_related("user").get(user=user)
    except DriverProfile.DoesNotExist:
        raise ResourceNotFound("DriverProfile")


# ─── Driver Profile ───────────────────────────────────────────────────────────

class DriverProfileView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(tags=["Driver"])
    def get(self, request):
        driver = _get_driver(request.user)
        return success_response(data=DriverProfileSerializer(driver).data)

    @extend_schema(request=DriverProfileUpdateSerializer, tags=["Driver"])
    def patch(self, request):
        driver = _get_driver(request.user)
        ser    = DriverProfileUpdateSerializer(driver, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        for field, value in ser.validated_data.items():
            setattr(driver, field, value)
        driver.save()
        return success_response(data=DriverProfileSerializer(driver).data, message="Profile updated.")


# ─── Availability Toggle ──────────────────────────────────────────────────────

class DriverAvailabilityView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(request=DriverAvailabilitySerializer, tags=["Driver"])
    def post(self, request):
        ser = DriverAvailabilitySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        driver = _get_driver(request.user)
        driver.is_available = ser.validated_data["is_available"]
        if "is_online" in ser.validated_data:
            driver.is_online = ser.validated_data["is_online"]
        driver.save(update_fields=["is_available", "is_online", "updated_at"])
        return success_response(data={
            "is_available": driver.is_available,
            "is_online":    driver.is_online,
        }, message=f"Availability set to {'available' if driver.is_available else 'unavailable'}.")


# ─── Location Update ──────────────────────────────────────────────────────────

class DriverLocationView(APIView):
    """Accepts real-time GPS updates from the driver app."""
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(request=DriverLocationUpdateSerializer, tags=["Driver"])
    def post(self, request):
        ser = DriverLocationUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d   = ser.validated_data
        driver = _get_driver(request.user)
        DeliveryService.update_driver_location(
            driver=driver,
            latitude=d["latitude"],
            longitude=d["longitude"],
            accuracy=d.get("accuracy"),
            speed_kmh=d.get("speed_kmh"),
            delivery_id=str(d["delivery_id"]) if d.get("delivery_id") else None,
        )
        return success_response(message="Location updated.")


# ─── Driver Deliveries ────────────────────────────────────────────────────────

class DriverDeliveryListView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(tags=["Driver"])
    def get(self, request):
        driver        = _get_driver(request.user)
        status_filter = request.query_params.get("status")
        qs            = DeliveryService.list_driver_deliveries(driver, status=status_filter)
        paginator     = StandardResultsPagination()
        page          = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(DeliverySerializer(page, many=True).data)


class DriverDeliveryDetailView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(tags=["Driver"])
    def get(self, request, delivery_id):
        driver   = _get_driver(request.user)
        delivery = DeliveryService.get_driver_delivery(str(delivery_id), driver)
        return success_response(data=DeliverySerializer(delivery).data)


class DriverUpdateDeliveryStatusView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(request=DeliveryStatusUpdateSerializer, tags=["Driver"])
    def post(self, request, delivery_id):
        driver   = _get_driver(request.user)
        delivery = DeliveryService.get_driver_delivery(str(delivery_id), driver)
        ser      = DeliveryStatusUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d        = ser.validated_data

        updated = DeliveryService.update_status(
            delivery=delivery,
            new_status=d["status"],
            driver=driver,
            note=d.get("note", ""),
            latitude=d.get("latitude"),
            longitude=d.get("longitude"),
            failure_reason=d.get("failure_reason", ""),
        )
        return success_response(
            data=DeliverySerializer(updated).data,
            message=f"Delivery status updated to {updated.status}.",
        )


# ─── Driver Earnings ─────────────────────────────────────────────────────────

class DriverEarningsView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(tags=["Driver"])
    def get(self, request):
        driver   = _get_driver(request.user)
        earnings = DriverEarning.objects.filter(
            driver=driver
        ).select_related("delivery__order").order_by("-created_at")
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(earnings, request)
        return paginator.get_paginated_response(DriverEarningSerializer(page, many=True).data)


class DriverEarningsSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsDriver]

    @extend_schema(tags=["Driver"])
    def get(self, request):
        from django.db.models import Sum, Count
        from django.utils import timezone
        from datetime import timedelta

        driver = _get_driver(request.user)
        now    = timezone.now()

        all_time = DriverEarning.objects.filter(driver=driver).aggregate(
            total=Sum("net_earning"), count=Count("id")
        )
        this_month = DriverEarning.objects.filter(
            driver=driver,
            created_at__gte=now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
        ).aggregate(total=Sum("net_earning"), count=Count("id"))
        pending = DriverEarning.objects.filter(driver=driver, paid_out=False).aggregate(
            total=Sum("net_earning")
        )

        return success_response(data={
            "total_earnings":     all_time["total"] or 0,
            "total_deliveries":   all_time["count"] or 0,
            "this_month_earnings": this_month["total"] or 0,
            "this_month_deliveries": this_month["count"] or 0,
            "pending_payout":     pending["total"] or 0,
            "rating":             driver.rating,
            "rating_count":       driver.rating_count,
        })
