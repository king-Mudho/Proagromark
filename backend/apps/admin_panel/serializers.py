"""
apps/admin_panel/serializers.py
"""

from decimal import Decimal
from rest_framework import serializers
from apps.accounts.serializers import UserSerializer
from .models import DailySnapshot, PlatformConfig, AdminActionLog


class DailySnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DailySnapshot
        fields = "__all__"
        read_only_fields = fields


class DashboardSummarySerializer(serializers.Serializer):
    period_days               = serializers.IntegerField()
    total_orders              = serializers.IntegerField()
    orders_delivered          = serializers.IntegerField()
    orders_cancelled          = serializers.IntegerField()
    total_revenue             = serializers.DecimalField(max_digits=14, decimal_places=2)
    platform_commission       = serializers.DecimalField(max_digits=12, decimal_places=2)
    new_users                 = serializers.IntegerField()
    new_farmers               = serializers.IntegerField()
    new_customers             = serializers.IntegerField()
    payments_confirmed        = serializers.IntegerField()
    payments_failed           = serializers.IntegerField()
    deliveries_completed      = serializers.IntegerField()
    avg_payment_success_rate  = serializers.FloatField()
    today_orders              = serializers.IntegerField()
    today_revenue             = serializers.DecimalField(max_digits=12, decimal_places=2)
    revenue_trend_7d          = serializers.FloatField()
    chart_data                = serializers.ListField()


class PlatformConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model  = PlatformConfig
        fields = ["key", "value", "description", "data_type", "is_public", "updated_at"]
        read_only_fields = ["key", "data_type", "updated_at"]


class PlatformConfigUpdateSerializer(serializers.Serializer):
    value = serializers.CharField()


class AdminActionLogSerializer(serializers.ModelSerializer):
    admin_email = serializers.CharField(source="admin.email", read_only=True)

    class Meta:
        model  = AdminActionLog
        fields = [
            "id", "admin_email", "action", "target_type",
            "target_id", "details", "ip_address", "created_at",
        ]
        read_only_fields = fields


# ── User management serializers ───────────────────────────────────────────────

class AdminUserListSerializer(serializers.Serializer):
    id          = serializers.UUIDField()
    email       = serializers.EmailField()
    full_name   = serializers.SerializerMethodField()
    phone       = serializers.CharField()
    role        = serializers.CharField()
    is_active   = serializers.BooleanField()
    is_verified = serializers.BooleanField()
    created_at  = serializers.DateTimeField()

    def get_full_name(self, obj) -> str:
        return getattr(obj, "full_name", "") or f"{obj.first_name} {obj.last_name}".strip()


class AdminUserDetailSerializer(serializers.Serializer):
    id          = serializers.UUIDField()
    email       = serializers.EmailField()
    phone       = serializers.CharField()
    first_name  = serializers.CharField()
    last_name   = serializers.CharField()
    role        = serializers.CharField()
    is_active   = serializers.BooleanField()
    is_verified = serializers.BooleanField()
    created_at  = serializers.DateTimeField()
    last_login  = serializers.DateTimeField(allow_null=True)


class AdminUserStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()
    reason    = serializers.CharField(required=False, allow_blank=True)


# ── Top performers ────────────────────────────────────────────────────────────

class TopFarmerSerializer(serializers.Serializer):
    id              = serializers.UUIDField()
    farm_name       = serializers.CharField()
    rating          = serializers.DecimalField(max_digits=3, decimal_places=2)
    period_revenue  = serializers.DecimalField(max_digits=14, decimal_places=2, allow_null=True)
    period_orders   = serializers.IntegerField(allow_null=True)
    total_orders    = serializers.IntegerField()


class TopProductSerializer(serializers.Serializer):
    product__id      = serializers.UUIDField()
    product__name    = serializers.CharField()
    product__unit    = serializers.CharField()
    total_sold       = serializers.IntegerField()
    total_revenue    = serializers.DecimalField(max_digits=14, decimal_places=2)
    order_count      = serializers.IntegerField()
