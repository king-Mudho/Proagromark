"""
apps/admin_panel/analytics.py

All platform analytics computation.
Designed to be called by Celery tasks and admin API views.
Never called in hot request paths — always async or cached.
"""

import logging
from datetime import timedelta, date
from decimal import Decimal

from django.db.models import Sum, Count, Avg, Q, F
from django.utils import timezone

from .models import DailySnapshot

logger = logging.getLogger("apps.admin_panel")


class AnalyticsService:

    # ── Daily Snapshot ────────────────────────────────────────────────────────

    @staticmethod
    def compute_daily_snapshot(target_date: date = None) -> DailySnapshot:
        """
        Compute all platform metrics for the given date and upsert a DailySnapshot.
        Called by Celery Beat at midnight.
        """
        from django.contrib.auth import get_user_model
        from apps.orders.models import Order
        from apps.products.models import Product
        from apps.payments.models import Payment, PaymentStatus
        from apps.logistics.models import Delivery, DeliveryStatus
        from apps.advisory.models import ChatSession, ChatMessage
        from apps.farmers.models import FarmerProfile, KYCStatus

        if target_date is None:
            target_date = (timezone.now() - timedelta(days=1)).date()

        User = get_user_model()

        # Date range
        day_start = timezone.datetime.combine(target_date, timezone.datetime.min.time()).replace(tzinfo=timezone.utc)
        day_end   = day_start + timedelta(days=1)

        def on_day(qs):
            return qs.filter(created_at__gte=day_start, created_at__lt=day_end)

        # User metrics
        new_users     = on_day(User.objects.all()).count()
        new_farmers   = on_day(User.objects.filter(role="FARMER")).count()
        new_customers = on_day(User.objects.filter(role="CUSTOMER")).count()
        new_drivers   = on_day(User.objects.filter(role="DRIVER")).count()
        total_users   = User.objects.filter(is_active=True).count()
        active_cutoff = timezone.now() - timedelta(days=30)
        active_users  = User.objects.filter(last_login__gte=active_cutoff).count()

        # Order metrics
        orders_qs         = on_day(Order.objects)
        orders_placed     = orders_qs.count()
        orders_delivered  = orders_qs.filter(status="DELIVERED").count()
        orders_cancelled  = orders_qs.filter(status="CANCELLED").count()
        orders_rejected   = orders_qs.filter(status="REJECTED").count()

        # Revenue metrics
        revenue_agg = on_day(Order.objects.filter(status="DELIVERED")).aggregate(
            gross=Sum("gross_amount"),
            commission=Sum("commission_amount"),
            farmer=Sum("net_amount"),
        )
        gross_revenue       = revenue_agg["gross"]       or Decimal("0")
        platform_commission = revenue_agg["commission"]  or Decimal("0")
        farmer_payouts      = revenue_agg["farmer"]      or Decimal("0")

        # Product metrics
        new_products    = on_day(Product.all_objects).count()
        active_products = Product.objects.filter(status="ACTIVE").count()

        # KYC metrics
        kyc_submitted = on_day(FarmerProfile.all_objects.filter(kyc_status="PENDING")).count()
        kyc_approved  = on_day(FarmerProfile.all_objects.filter(kyc_status="APPROVED")).count()
        kyc_rejected  = on_day(FarmerProfile.all_objects.filter(kyc_status="REJECTED")).count()
        kyc_pending   = FarmerProfile.all_objects.filter(kyc_status="PENDING").count()

        # Delivery metrics
        deliveries_completed = on_day(Delivery.all_objects.filter(status="DELIVERED")).count()
        deliveries_failed    = on_day(Delivery.all_objects.filter(status="FAILED")).count()

        # Average delivery time (picked_up → delivered)
        avg_minutes = 0.0
        completed_with_times = Delivery.all_objects.filter(
            status="DELIVERED",
            delivered_at__date=target_date,
            picked_up_at__isnull=False,
        )
        if completed_with_times.exists():
            total_mins = sum(
                (d.delivered_at - d.picked_up_at).total_seconds() / 60
                for d in completed_with_times
                if d.delivered_at and d.picked_up_at
            )
            count = completed_with_times.count()
            avg_minutes = round(total_mins / count, 1) if count > 0 else 0.0

        # Payment metrics
        payments_qs         = on_day(Payment.all_objects)
        payments_initiated  = payments_qs.count()
        payments_confirmed  = payments_qs.filter(status=PaymentStatus.PAID).count()
        payments_failed_cnt = payments_qs.filter(status=PaymentStatus.FAILED).count()
        success_rate        = (
            (payments_confirmed / payments_initiated * 100) if payments_initiated > 0 else 0.0
        )

        # Advisory metrics
        advisory_sessions = on_day(ChatSession.all_objects).count()
        advisory_messages = ChatMessage.objects.filter(
            created_at__gte=day_start, created_at__lt=day_end
        ).count()

        # Upsert snapshot
        snapshot, _ = DailySnapshot.objects.update_or_create(
            date=target_date,
            defaults={
                "new_users":           new_users,
                "new_farmers":         new_farmers,
                "new_customers":       new_customers,
                "new_drivers":         new_drivers,
                "total_users":         total_users,
                "active_users":        active_users,
                "orders_placed":       orders_placed,
                "orders_delivered":    orders_delivered,
                "orders_cancelled":    orders_cancelled,
                "orders_rejected":     orders_rejected,
                "gross_revenue":       gross_revenue,
                "platform_commission": platform_commission,
                "farmer_payouts":      farmer_payouts,
                "new_products":        new_products,
                "active_products":     active_products,
                "kyc_submitted":       kyc_submitted,
                "kyc_approved":        kyc_approved,
                "kyc_rejected":        kyc_rejected,
                "kyc_pending":         kyc_pending,
                "deliveries_completed": deliveries_completed,
                "deliveries_failed":    deliveries_failed,
                "avg_delivery_minutes": avg_minutes,
                "payments_initiated":   payments_initiated,
                "payments_confirmed":   payments_confirmed,
                "payments_failed":      payments_failed_cnt,
                "payment_success_rate": round(success_rate, 1),
                "advisory_sessions":    advisory_sessions,
                "advisory_messages":    advisory_messages,
            }
        )

        logger.info("Daily snapshot computed for %s — revenue: $%s", target_date, gross_revenue)
        return snapshot

    # ── Dashboard Summary ─────────────────────────────────────────────────────

    @staticmethod
    def get_dashboard_summary(days: int = 30) -> dict:
        """
        Returns aggregated metrics for the last N days.
        Used by the admin dashboard.
        """
        since = timezone.now().date() - timedelta(days=days)
        snapshots = DailySnapshot.objects.filter(date__gte=since).order_by("date")

        if not snapshots.exists():
            return AnalyticsService._empty_summary()

        agg = snapshots.aggregate(
            total_orders=Sum("orders_placed"),
            total_delivered=Sum("orders_delivered"),
            total_cancelled=Sum("orders_cancelled"),
            total_revenue=Sum("gross_revenue"),
            total_commission=Sum("platform_commission"),
            new_users=Sum("new_users"),
            new_farmers=Sum("new_farmers"),
            new_customers=Sum("new_customers"),
            payments_confirmed=Sum("payments_confirmed"),
            payments_failed=Sum("payments_failed"),
            deliveries_completed=Sum("deliveries_completed"),
            avg_success_rate=Avg("payment_success_rate"),
        )

        # Today's live metrics (direct DB — snapshots always lag by 1 day)
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        from apps.orders.models import Order
        from apps.payments.models import Payment, PaymentStatus

        today_orders  = Order.objects.filter(created_at__gte=today_start).count()
        today_revenue = Order.objects.filter(
            created_at__gte=today_start, status="DELIVERED"
        ).aggregate(total=Sum("gross_amount"))["total"] or Decimal("0")

        # Trend: compare last 7 days vs prior 7 days
        last_7   = DailySnapshot.objects.filter(date__gte=timezone.now().date() - timedelta(days=7))
        prior_7  = DailySnapshot.objects.filter(
            date__gte=timezone.now().date() - timedelta(days=14),
            date__lt=timezone.now().date() - timedelta(days=7),
        )
        last_7_rev  = last_7.aggregate(t=Sum("gross_revenue"))["t"] or Decimal("0")
        prior_7_rev = prior_7.aggregate(t=Sum("gross_revenue"))["t"] or Decimal("0")
        revenue_trend = float(
            ((last_7_rev - prior_7_rev) / prior_7_rev * 100) if prior_7_rev > 0 else 0
        )

        return {
            "period_days":         days,
            "total_orders":        agg["total_orders"]        or 0,
            "orders_delivered":    agg["total_delivered"]     or 0,
            "orders_cancelled":    agg["total_cancelled"]     or 0,
            "total_revenue":       agg["total_revenue"]       or Decimal("0"),
            "platform_commission": agg["total_commission"]    or Decimal("0"),
            "new_users":           agg["new_users"]           or 0,
            "new_farmers":         agg["new_farmers"]         or 0,
            "new_customers":       agg["new_customers"]       or 0,
            "payments_confirmed":  agg["payments_confirmed"]  or 0,
            "payments_failed":     agg["payments_failed"]     or 0,
            "deliveries_completed": agg["deliveries_completed"] or 0,
            "avg_payment_success_rate": round(agg["avg_success_rate"] or 0, 1),
            "today_orders":        today_orders,
            "today_revenue":       today_revenue,
            "revenue_trend_7d":    round(revenue_trend, 1),
            "chart_data":          AnalyticsService._build_chart_data(snapshots),
        }

    @staticmethod
    def _build_chart_data(snapshots) -> list:
        return [
            {
                "date":       str(s.date),
                "revenue":    float(s.gross_revenue),
                "orders":     s.orders_placed,
                "users":      s.new_users,
                "commission": float(s.platform_commission),
            }
            for s in snapshots
        ]

    @staticmethod
    def _empty_summary() -> dict:
        return {
            "period_days": 30, "total_orders": 0, "orders_delivered": 0,
            "orders_cancelled": 0, "total_revenue": Decimal("0"),
            "platform_commission": Decimal("0"), "new_users": 0,
            "new_farmers": 0, "new_customers": 0, "payments_confirmed": 0,
            "payments_failed": 0, "deliveries_completed": 0,
            "avg_payment_success_rate": 0, "today_orders": 0,
            "today_revenue": Decimal("0"), "revenue_trend_7d": 0, "chart_data": [],
        }

    # ── Top Performers ────────────────────────────────────────────────────────

    @staticmethod
    def get_top_farmers(days: int = 30, limit: int = 10) -> list:
        from apps.orders.models import Order
        from apps.farmers.models import FarmerProfile

        since = timezone.now() - timedelta(days=days)
        return list(
            FarmerProfile.objects.filter(
                orders__created_at__gte=since,
                orders__status="DELIVERED",
            ).annotate(
                period_revenue=Sum("orders__gross_amount"),
                period_orders=Count("orders"),
            ).order_by("-period_revenue")[:limit]
            .select_related("user")
            .values(
                "id", "user__first_name", "user__last_name",
                "farm_name", "rating", "total_orders",
                "period_revenue", "period_orders",
            )
        )

    @staticmethod
    def get_top_products(days: int = 30, limit: int = 10) -> list:
        from apps.orders.models import OrderItem

        since = timezone.now() - timedelta(days=days)
        return list(
            OrderItem.objects.filter(
                order__created_at__gte=since,
                order__status="DELIVERED",
            ).values("product__id", "product__name", "product__unit").annotate(
                total_sold=Sum("quantity"),
                total_revenue=Sum("subtotal"),
                order_count=Count("order", distinct=True),
            ).order_by("-total_revenue")[:limit]
        )

    @staticmethod
    def get_revenue_by_province(days: int = 30) -> list:
        from apps.orders.models import Order

        since = timezone.now() - timedelta(days=days)
        return list(
            Order.objects.filter(
                created_at__gte=since, status="DELIVERED",
                farmer__province__gt="",
            ).values("farmer__province").annotate(
                revenue=Sum("gross_amount"),
                orders=Count("id"),
            ).order_by("-revenue")
        )

    @staticmethod
    def get_user_growth(days: int = 30) -> list:
        """Returns per-day new user counts for the chart."""
        from django.contrib.auth import get_user_model
        from django.db.models.functions import TruncDate

        User = get_user_model()
        since = timezone.now() - timedelta(days=days)
        return list(
            User.objects.filter(created_at__gte=since)
            .annotate(day=TruncDate("created_at"))
            .values("day", "role")
            .annotate(count=Count("id"))
            .order_by("day")
        )

    @staticmethod
    def get_kyc_pipeline() -> dict:
        from apps.farmers.models import FarmerProfile, KYCStatus

        return {
            "pending":  FarmerProfile.all_objects.filter(kyc_status=KYCStatus.PENDING).count(),
            "approved": FarmerProfile.all_objects.filter(kyc_status=KYCStatus.APPROVED).count(),
            "rejected": FarmerProfile.all_objects.filter(kyc_status=KYCStatus.REJECTED).count(),
        }
