"""
apps/farmers/services.py
All farmer business logic. Views are thin — they call services.
"""

import logging
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.utils import timezone

from apps.core.exceptions import (
    BusinessRuleViolation,
    PermissionDeniedError,
    ResourceNotFound,
)
from apps.core.utils import generate_reference
from .models import FarmerProfile, FarmerBankDetails, FarmerPayout, KYCStatus

logger = logging.getLogger("apps.farmers")


class FarmerProfileService:

    @staticmethod
    def get_profile(user) -> FarmerProfile:
        try:
            return FarmerProfile.objects.select_related("user").get(user=user)
        except FarmerProfile.DoesNotExist:
            raise ResourceNotFound("FarmerProfile")

    @staticmethod
    def get_public_profile(farmer_id: str) -> FarmerProfile:
        try:
            return FarmerProfile.objects.select_related("user").get(
                id=farmer_id, is_active=True, kyc_status=KYCStatus.APPROVED
            )
        except FarmerProfile.DoesNotExist:
            raise ResourceNotFound("Farmer", farmer_id)

    @staticmethod
    def update_profile(farmer: FarmerProfile, data: dict) -> FarmerProfile:
        for field, value in data.items():
            setattr(farmer, field, value)
        farmer.save()
        return farmer

    @staticmethod
    def get_dashboard_stats(farmer: FarmerProfile) -> dict:
        from apps.products.models import Product
        from apps.orders.models import Order

        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)

        products_qs = Product.objects.filter(farmer=farmer)
        orders_qs   = Order.objects.filter(farmer=farmer)

        revenue_30d = orders_qs.filter(
            created_at__gte=thirty_days_ago,
            status__in=["DELIVERED"],
        ).aggregate(total=Sum("gross_amount"))["total"] or Decimal("0")

        orders_30d = orders_qs.filter(
            created_at__gte=thirty_days_ago
        ).count()

        pending_payout = orders_qs.filter(
            status="DELIVERED",
            payment__status="PAID",
        ).aggregate(
            total=Sum("net_amount")
        )["total"] or Decimal("0")

        # Subtract already-paid payouts
        paid_payouts = FarmerPayout.objects.filter(
            farmer=farmer,
            status=FarmerPayout.PayoutStatus.COMPLETED,
        ).aggregate(total=Sum("net_amount"))["total"] or Decimal("0")

        return {
            "total_products":       farmer.total_products,
            "active_products":      products_qs.filter(status="ACTIVE").count(),
            "total_orders":         farmer.total_orders,
            "pending_orders":       orders_qs.filter(status__in=["PENDING", "ACCEPTED", "PROCESSING"]).count(),
            "total_revenue":        farmer.total_sales_amount,
            "pending_payout":       max(pending_payout - paid_payouts, Decimal("0")),
            "rating":               farmer.rating,
            "rating_count":         farmer.rating_count,
            "revenue_last_30_days": revenue_30d,
            "orders_last_30_days":  orders_30d,
            "kyc_status":           farmer.kyc_status,
        }

    @staticmethod
    def recalculate_rating(farmer: FarmerProfile) -> None:
        from .models import FarmerRating
        result = FarmerRating.objects.filter(farmer=farmer).aggregate(
            avg=models.Avg("score"), count=Count("id")
        )
        farmer.rating       = result["avg"] or Decimal("0")
        farmer.rating_count = result["count"] or 0
        farmer.save(update_fields=["rating", "rating_count"])

    @staticmethod
    def update_sales_stats(farmer: FarmerProfile) -> None:
        from apps.orders.models import Order
        result = Order.objects.filter(
            farmer=farmer, status="DELIVERED"
        ).aggregate(
            total_orders=Count("id"),
            total_amount=Sum("gross_amount"),
        )
        farmer.total_orders       = result["total_orders"] or 0
        farmer.total_sales_amount = result["total_amount"] or Decimal("0")
        farmer.save(update_fields=["total_orders", "total_sales_amount"])


class KYCService:

    @staticmethod
    @transaction.atomic
    def submit_kyc(farmer: FarmerProfile, data: dict) -> FarmerProfile:
        if farmer.kyc_status == KYCStatus.APPROVED:
            raise BusinessRuleViolation("Your KYC is already approved.")

        farmer.id_document_type   = data["id_document_type"]
        farmer.id_document        = data["id_document"]
        if data.get("business_registration"):
            farmer.business_registration = data["business_registration"]

        farmer.kyc_status        = KYCStatus.PENDING
        farmer.kyc_submitted_at  = timezone.now()
        farmer.kyc_rejection_reason = ""
        farmer.save()

        # Notify admins
        from apps.notifications.tasks import notify_admin_kyc_submission
        notify_admin_kyc_submission.delay(farmer_id=str(farmer.id))

        logger.info("KYC submitted for farmer %s", farmer.id)
        return farmer

    @staticmethod
    @transaction.atomic
    def review_kyc(farmer: FarmerProfile, action: str, rejection_reason: str, reviewed_by) -> FarmerProfile:
        if farmer.kyc_status not in [KYCStatus.PENDING]:
            raise BusinessRuleViolation(
                f"Cannot review a KYC with status '{farmer.kyc_status}'. Only PENDING submissions can be reviewed."
            )

        if action == "APPROVE":
            farmer.kyc_status = KYCStatus.APPROVED
            farmer.kyc_rejection_reason = ""
        else:
            farmer.kyc_status = KYCStatus.REJECTED
            farmer.kyc_rejection_reason = rejection_reason

        farmer.kyc_reviewed_at = timezone.now()
        farmer.kyc_reviewed_by = reviewed_by
        farmer.save()

        # Notify farmer
        from apps.notifications.tasks import notify_farmer_kyc_result
        notify_farmer_kyc_result.delay(
            farmer_id=str(farmer.id),
            status=farmer.kyc_status,
            reason=rejection_reason,
        )

        logger.info("KYC %s for farmer %s by %s", action, farmer.id, reviewed_by.id)
        return farmer


class BankDetailsService:

    @staticmethod
    def get_or_none(farmer: FarmerProfile):
        try:
            return FarmerBankDetails.objects.get(farmer=farmer)
        except FarmerBankDetails.DoesNotExist:
            return None

    @staticmethod
    @transaction.atomic
    def upsert(farmer: FarmerProfile, data: dict) -> FarmerBankDetails:
        details, created = FarmerBankDetails.objects.get_or_create(farmer=farmer)
        for field, value in data.items():
            setattr(details, field, value)
        details.is_verified = False  # re-verify on every update
        details.save()
        return details


class PayoutService:

    @staticmethod
    def list_payouts(farmer: FarmerProfile):
        return FarmerPayout.objects.filter(farmer=farmer).order_by("-created_at")

    @staticmethod
    @transaction.atomic
    def create_payout(farmer: FarmerProfile, amount: Decimal, period_start, period_end, processed_by) -> FarmerPayout:
        commission_pct = Decimal(str(settings.PLATFORM_COMMISSION_PERCENT))
        commission     = (amount * commission_pct / 100).quantize(Decimal("0.01"))
        net            = (amount - commission).quantize(Decimal("0.01"))

        payout = FarmerPayout.objects.create(
            farmer=farmer,
            amount=amount,
            commission_deducted=commission,
            net_amount=net,
            status=FarmerPayout.PayoutStatus.PENDING,
            reference=generate_reference("PAY"),
            period_start=period_start,
            period_end=period_end,
            processed_by=processed_by,
        )

        from apps.notifications.tasks import notify_farmer_payout_initiated
        notify_farmer_payout_initiated.delay(
            farmer_id=str(farmer.id),
            amount=str(net),
            reference=payout.reference,
        )

        return payout


# fix missing import
import django.db.models as models
