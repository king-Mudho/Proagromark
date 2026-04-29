
"""
apps/payments/models.py

Full payment system:
  - Payment          — one per order, tracks method, status, provider reference
  - PaymentSplit     — records platform commission vs farmer net per payment
  - Refund           — partial or full refund record
  - WebhookLog       — immutable log of every inbound webhook from Paynow / EcoCash
"""

import uuid
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from apps.core.models import BaseModel


# ─── Choices ──────────────────────────────────────────────────────────────────

class PaymentMethod(models.TextChoices):
    PAYNOW   = "PAYNOW",   "Paynow (card/bank)"
    ECOCASH  = "ECOCASH",  "EcoCash"
    ONEMONEY = "ONEMONEY", "OneMoney"
    CASH     = "CASH",     "Cash on Delivery"


class PaymentStatus(models.TextChoices):
    PENDING    = "PENDING",    "Pending"
    INITIATED  = "INITIATED",  "Initiated"
    AWAITING   = "AWAITING",   "Awaiting"
    PAID       = "PAID",       "Paid"
    FAILED     = "FAILED",     "Failed"
    CANCELLED  = "CANCELLED",  "Cancelled"
    REFUNDED   = "REFUNDED",   "Refunded"
    PARTIAL_REFUND = "PARTIAL_REFUND", "Partially Refunded"


class RefundStatus(models.TextChoices):
    PENDING    = "PENDING",    "Pending"
    PROCESSING = "PROCESSING", "Processing"
    COMPLETED  = "COMPLETED",  "Completed"
    FAILED     = "FAILED",     "Failed"


# ─── Payment ──────────────────────────────────────────────────────────────────

class Payment(BaseModel):
    """
    One payment record per order.
    Tracks the full lifecycle from initiation through confirmation.
    """

    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order     = models.OneToOneField(
        "orders.Order", on_delete=models.PROTECT, related_name="payment"
    )
    method    = models.CharField(
        max_length=20, choices=PaymentMethod.choices, db_index=True
    )
    status    = models.CharField(
        max_length=20, choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING, db_index=True,
    )

    # Amounts
    amount    = models.DecimalField(max_digits=12, decimal_places=2)
    currency  = models.CharField(max_length=3, default="USD")

    # Provider references
    reference          = models.CharField(max_length=100, unique=True, db_index=True)
    provider_reference = models.CharField(max_length=200, blank=True, default="")
    paynow_redirect_url = models.URLField(blank=True, default="")
    paynow_poll_url     = models.URLField(blank=True, default="")

    # Mobile money fields
    mobile_number      = models.CharField(max_length=20, blank=True, default="")

    # Confirmation
    confirmed_at       = models.DateTimeField(null=True, blank=True)
    confirmation_data  = models.JSONField(default=dict)

    # Retry tracking
    retry_count        = models.PositiveSmallIntegerField(default=0)
    last_polled_at     = models.DateTimeField(null=True, blank=True)
    next_poll_at       = models.DateTimeField(null=True, blank=True)

    # Initiated by
    initiated_by       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name="initiated_payments",
    )

    class Meta:
        db_table = "payments_payment"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["status", "next_poll_at"]),
            models.Index(fields=["order", "status"]),
        ]

    def __str__(self):
        return f"Payment {self.reference} [{self.status}] ${self.amount}"

    @property
    def is_confirmed(self) -> bool:
        return self.status == PaymentStatus.PAID

    @property
    def is_pending_confirmation(self) -> bool:
        return self.status in (PaymentStatus.INITIATED, PaymentStatus.AWAITING)

    @property
    def can_retry(self) -> bool:
        return self.status in (PaymentStatus.FAILED, PaymentStatus.CANCELLED) and self.retry_count < 5


# ─── Payment Split ─────────────────────────────────────────────────────────────

class PaymentSplit(BaseModel):
    """
    Records the financial split between platform and farmer for a confirmed payment.
    Immutable.
    """

    payment            = models.OneToOneField(Payment, on_delete=models.CASCADE, related_name="split")
    farmer             = models.ForeignKey(
        "farmers.FarmerProfile", on_delete=models.PROTECT, related_name="payment_splits"
    )
    gross_amount       = models.DecimalField(max_digits=12, decimal_places=2)
    commission_percent = models.DecimalField(max_digits=5,  decimal_places=2)
    commission_amount  = models.DecimalField(max_digits=10, decimal_places=2)
    net_farmer_amount  = models.DecimalField(max_digits=12, decimal_places=2)
    payout_reference   = models.CharField(max_length=100, blank=True, default="")
    payout_completed   = models.BooleanField(default=False, db_index=True)
    payout_completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payments_split"

    def __str__(self):
        return f"Split for {self.payment.reference} — farmer ${self.net_farmer_amount}"


# ─── Refund ───────────────────────────────────────────────────────────────────

class Refund(BaseModel):
    """Refund record — full or partial."""

    payment        = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="refunds")
    amount         = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    reason         = models.TextField()
    status         = models.CharField(
        max_length=20, choices=RefundStatus.choices,
        default=RefundStatus.PENDING, db_index=True,
    )
    provider_refund_id = models.CharField(max_length=200, blank=True, default="")
    initiated_by   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="initiated_refunds",
    )
    processed_at   = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payments_refund"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Refund ${self.amount} for {self.payment.reference} [{self.status}]"


# ─── Webhook Log ───────────────────────────────────────────────────────────────

class WebhookLog(models.Model):
    """
    Immutable log of every inbound webhook from Paynow / EcoCash / OneMoney.
    Never deleted — audit trail.
    """

    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source        = models.CharField(max_length=30, db_index=True)
    payment_ref   = models.CharField(max_length=100, blank=True, db_index=True)
    raw_payload   = models.JSONField()
    headers       = models.JSONField(default=dict)
    ip_address    = models.GenericIPAddressField(null=True, blank=True)
    processed     = models.BooleanField(default=False, db_index=True)
    processing_error = models.TextField(blank=True, default="")
    created_at    = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "payments_webhook_log"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Webhook [{self.source}] ref={self.payment_ref} processed={self.processed}"

