"""
apps/admin_panel/models.py

Admin & Analytics models:
  - DailySnapshot     — pre-aggregated daily metrics (computed by Celery Beat)
  - PlatformConfig    — key-value platform settings editable by admins
  - AdminActionLog    — record of every admin action for accountability
"""

import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings


class DailySnapshot(models.Model):
    """
    Pre-aggregated daily platform metrics.
    Computed by Celery Beat at midnight — never computed on-the-fly.
    Immutable once created; each date has at most one record.
    """

    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date          = models.DateField(unique=True, db_index=True)

    # User metrics
    new_users          = models.PositiveIntegerField(default=0)
    new_farmers        = models.PositiveIntegerField(default=0)
    new_customers      = models.PositiveIntegerField(default=0)
    new_drivers        = models.PositiveIntegerField(default=0)
    total_users        = models.PositiveIntegerField(default=0)
    active_users       = models.PositiveIntegerField(default=0)   # logged in last 30 days

    # Order metrics
    orders_placed      = models.PositiveIntegerField(default=0)
    orders_delivered   = models.PositiveIntegerField(default=0)
    orders_cancelled   = models.PositiveIntegerField(default=0)
    orders_rejected    = models.PositiveIntegerField(default=0)

    # Revenue metrics
    gross_revenue      = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    platform_commission = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    farmer_payouts     = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))

    # Product metrics
    new_products       = models.PositiveIntegerField(default=0)
    active_products    = models.PositiveIntegerField(default=0)

    # KYC metrics
    kyc_submitted      = models.PositiveIntegerField(default=0)
    kyc_approved       = models.PositiveIntegerField(default=0)
    kyc_rejected       = models.PositiveIntegerField(default=0)
    kyc_pending        = models.PositiveIntegerField(default=0)

    # Delivery metrics
    deliveries_completed = models.PositiveIntegerField(default=0)
    deliveries_failed    = models.PositiveIntegerField(default=0)
    avg_delivery_minutes = models.FloatField(default=0)

    # Payment metrics
    payments_initiated   = models.PositiveIntegerField(default=0)
    payments_confirmed   = models.PositiveIntegerField(default=0)
    payments_failed      = models.PositiveIntegerField(default=0)
    payment_success_rate = models.FloatField(default=0)      # 0–100 %

    # Advisory
    advisory_sessions    = models.PositiveIntegerField(default=0)
    advisory_messages    = models.PositiveIntegerField(default=0)

    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "admin_daily_snapshot"
        ordering = ["-date"]

    def __str__(self):
        return f"Snapshot({self.date}) — ${self.gross_revenue}"


class PlatformConfig(models.Model):
    """
    DB-driven platform configuration.
    Admins can change settings like commission %, delivery fee, maintenance mode
    without a code deploy.
    """

    key         = models.CharField(max_length=100, unique=True, db_index=True)
    value       = models.TextField()
    description = models.TextField(blank=True, default="")
    data_type   = models.CharField(
        max_length=20,
        choices=[
            ("string",  "String"),
            ("integer", "Integer"),
            ("decimal", "Decimal"),
            ("boolean", "Boolean"),
            ("json",    "JSON"),
        ],
        default="string",
    )
    is_public   = models.BooleanField(
        default=False,
        help_text="If True, exposed to frontend via /api/v1/admin-panel/config/",
    )
    updated_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="config_updates",
    )
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "admin_platform_config"
        ordering = ["key"]

    def __str__(self):
        return f"Config({self.key}={self.value[:40]})"

    def typed_value(self):
        """Returns the value cast to its declared data_type."""
        if self.data_type == "integer":
            return int(self.value)
        if self.data_type == "decimal":
            return Decimal(self.value)
        if self.data_type == "boolean":
            return self.value.lower() in ("true", "1", "yes")
        if self.data_type == "json":
            import json
            return json.loads(self.value)
        return self.value

    @classmethod
    def get(cls, key: str, default=None):
        try:
            cfg = cls.objects.get(key=key)
            return cfg.typed_value()
        except cls.DoesNotExist:
            return default


class AdminActionLog(models.Model):
    """
    Immutable record of every admin action.
    Supplements the generic AuditLog with admin-specific context.
    """

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    admin       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="admin_actions",
    )
    action      = models.CharField(max_length=100, db_index=True)
    target_type = models.CharField(max_length=50, blank=True)
    target_id   = models.CharField(max_length=36, blank=True)
    details     = models.JSONField(default=dict)
    ip_address  = models.GenericIPAddressField(null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "admin_action_log"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.admin.email}] {self.action} on {self.target_type}:{self.target_id}"
