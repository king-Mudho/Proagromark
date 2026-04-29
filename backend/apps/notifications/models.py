"""
apps/notifications/models.py

Notification system:
  - Notification      — one in-app notification per user per event
  - NotificationTemplate — message templates per event type and channel
  - NotificationDelivery — audit log for every channel send attempt
"""

import uuid
from django.db import models
from django.conf import settings
from apps.core.models import BaseModel, ActiveManager


# ─── Notification Type ────────────────────────────────────────────────────────

class NotificationType(models.TextChoices):
    # Order events
    ORDER_PLACED        = "ORDER_PLACED",        "Order Placed"
    ORDER_ACCEPTED      = "ORDER_ACCEPTED",       "Order Accepted"
    ORDER_PROCESSING    = "ORDER_PROCESSING",     "Order Processing"
    ORDER_READY         = "ORDER_READY",          "Order Ready"
    ORDER_DISPATCHED    = "ORDER_DISPATCHED",     "Order Dispatched"
    ORDER_DELIVERED     = "ORDER_DELIVERED",      "Order Delivered"
    ORDER_CANCELLED     = "ORDER_CANCELLED",      "Order Cancelled"
    ORDER_REJECTED      = "ORDER_REJECTED",       "Order Rejected"

    # Payment events
    PAYMENT_CONFIRMED   = "PAYMENT_CONFIRMED",   "Payment Confirmed"
    PAYMENT_FAILED      = "PAYMENT_FAILED",      "Payment Failed"
    REFUND_INITIATED    = "REFUND_INITIATED",    "Refund Initiated"
    PAYOUT_INITIATED    = "PAYOUT_INITIATED",    "Payout Initiated"

    # Delivery events
    DELIVERY_ASSIGNED   = "DELIVERY_ASSIGNED",   "Delivery Assigned"
    DELIVERY_PICKED_UP  = "DELIVERY_PICKED_UP",  "Delivery Picked Up"
    DELIVERY_IN_TRANSIT = "DELIVERY_IN_TRANSIT", "Delivery In Transit"
    DELIVERY_DELIVERED  = "DELIVERY_DELIVERED",  "Delivery Delivered"
    DELIVERY_FAILED     = "DELIVERY_FAILED",     "Delivery Failed"

    # KYC events
    KYC_SUBMITTED       = "KYC_SUBMITTED",       "KYC Submitted"
    KYC_APPROVED        = "KYC_APPROVED",        "KYC Approved"
    KYC_REJECTED        = "KYC_REJECTED",        "KYC Rejected"

    # Product events
    LOW_STOCK           = "LOW_STOCK",           "Low Stock Alert"
    OUT_OF_STOCK        = "OUT_OF_STOCK",        "Out of Stock"

    # Driver events
    NEW_DELIVERY_ASSIGNED = "NEW_DELIVERY_ASSIGNED", "New Delivery Assigned"

    # OTP
    OTP_LOGIN           = "OTP_LOGIN",           "OTP Login"
    OTP_VERIFY          = "OTP_VERIFY",          "OTP Phone Verify"
    PASSWORD_RESET      = "PASSWORD_RESET",      "Password Reset"

    # System
    GENERIC             = "GENERIC",             "Generic Notification"
    SYSTEM_ALERT        = "SYSTEM_ALERT",        "System Alert"


# ─── Notification Channel ─────────────────────────────────────────────────────

class NotificationChannel(models.TextChoices):
    IN_APP    = "IN_APP",    "In-App"
    SMS       = "SMS",       "SMS"
    WHATSAPP  = "WHATSAPP",  "WhatsApp"
    PUSH      = "PUSH",      "Push Notification"
    EMAIL     = "EMAIL",     "Email"


# ─── Notification ─────────────────────────────────────────────────────────────

class Notification(BaseModel):
    """
    In-app notification per user.
    One record per event per user — shown in the notification center.
    """

    user       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        db_index=True,
    )
    type       = models.CharField(
        max_length=40, choices=NotificationType.choices,
        default=NotificationType.GENERIC, db_index=True,
    )
    title      = models.CharField(max_length=200)
    body       = models.TextField()
    is_read    = models.BooleanField(default=False, db_index=True)
    read_at    = models.DateTimeField(null=True, blank=True)
    metadata   = models.JSONField(default=dict)   # {order_id, product_id, ...}
    deep_link  = models.CharField(max_length=500, blank=True, default="")

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["user", "is_read", "created_at"]),
            models.Index(fields=["user", "type"]),
        ]

    def __str__(self):
        return f"[{self.type}] {self.title} → {self.user.full_name}"

    def mark_read(self):
        from django.utils import timezone
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at", "updated_at"])


# ─── Notification Template ────────────────────────────────────────────────────

class NotificationTemplate(BaseModel):
    """
    DB-driven message templates per event type and channel.
    Supports {{variable}} placeholder substitution.
    Allows admins to edit notification copy without a code deploy.
    """

    event_type  = models.CharField(max_length=40, choices=NotificationType.choices, db_index=True)
    channel     = models.CharField(max_length=20, choices=NotificationChannel.choices, db_index=True)
    title       = models.CharField(max_length=200, blank=True, default="")
    body        = models.TextField()
    is_active   = models.BooleanField(default=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "notifications_template"
        constraints = [
            models.UniqueConstraint(
                fields=["event_type", "channel"],
                name="unique_template_per_event_channel",
            )
        ]

    def __str__(self):
        return f"Template: {self.event_type} / {self.channel}"

    def render(self, context: dict) -> tuple[str, str]:
        """Returns (rendered_title, rendered_body) with {{var}} substitution."""
        title = self.title
        body  = self.body
        for key, value in context.items():
            placeholder = f"{{{{{key}}}}}"
            title = title.replace(placeholder, str(value))
            body  = body.replace(placeholder, str(value))
        return title, body


# ─── Notification Delivery Log ────────────────────────────────────────────────

class NotificationDelivery(models.Model):
    """
    Immutable audit record for every channel send attempt.
    Never deleted — used for debugging and retry decisions.
    """

    class DeliveryStatus(models.TextChoices):
        PENDING  = "PENDING",  "Pending"
        SENT     = "SENT",     "Sent"
        FAILED   = "FAILED",   "Failed"
        SKIPPED  = "SKIPPED",  "Skipped"   # e.g. no FCM token

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    notification = models.ForeignKey(
        Notification, on_delete=models.CASCADE,
        null=True, blank=True, related_name="deliveries",
    )
    user         = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_deliveries"
    )
    channel      = models.CharField(max_length=20, choices=NotificationChannel.choices, db_index=True)
    status       = models.CharField(
        max_length=20, choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING, db_index=True,
    )
    recipient    = models.CharField(max_length=200, blank=True, default="")  # phone/email/fcm_token
    provider_id  = models.CharField(max_length=200, blank=True, default="")  # Twilio SID / Firebase MID
    error        = models.TextField(blank=True, default="")
    retry_count  = models.PositiveSmallIntegerField(default=0)
    created_at   = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notifications_delivery"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["user", "channel", "status"]),
            models.Index(fields=["status", "retry_count"]),
        ]

    def __str__(self):
        return f"Delivery [{self.channel}] → {self.recipient} [{self.status}]"
