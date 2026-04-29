"""
apps/payments/serializers.py
All payment serializers. Financial amounts always use DecimalField.
"""

from rest_framework import serializers
from .models import Payment, PaymentSplit, Refund, WebhookLog, PaymentMethod


# ─── Initiate payment ─────────────────────────────────────────────────────────

class InitiatePaymentSerializer(serializers.Serializer):
    order_id      = serializers.UUIDField()
    method        = serializers.ChoiceField(choices=PaymentMethod.choices)
    mobile_number = serializers.CharField(
        required=False, allow_blank=True, max_length=20
    )
    return_url    = serializers.URLField(required=False, allow_blank=True)

    def validate(self, attrs):
        method = attrs["method"]
        if method in ("ECOCASH", "ONEMONEY") and not attrs.get("mobile_number"):
            raise serializers.ValidationError({
                "mobile_number": "Mobile number is required for EcoCash/OneMoney payments."
            })
        return attrs

    def validate_mobile_number(self, value: str) -> str:
        import re
        if value:
            cleaned = re.sub(r"[\s\-]", "", value)
            if not re.match(r"^\+?2637[1-9]\d{7}$", cleaned):
                raise serializers.ValidationError(
                    "Enter a valid Zimbabwean mobile number."
                )
            return cleaned
        return value


# ─── Payment read ─────────────────────────────────────────────────────────────

class PaymentSerializer(serializers.ModelSerializer):
    order_reference = serializers.CharField(source="order.reference", read_only=True)
    split           = serializers.SerializerMethodField()

    class Meta:
        model  = Payment
        fields = [
            "id", "order_id", "order_reference",
            "method", "status", "amount", "currency",
            "reference", "provider_reference",
            "paynow_redirect_url",
            "mobile_number",
            "confirmed_at",
            "retry_count",
            "split",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_split(self, obj) -> dict | None:
        if hasattr(obj, "split") and obj.split:
            return PaymentSplitSerializer(obj.split).data
        return None


# ─── Payment split ────────────────────────────────────────────────────────────

class PaymentSplitSerializer(serializers.ModelSerializer):
    class Meta:
        model  = PaymentSplit
        fields = [
            "id", "gross_amount", "commission_percent",
            "commission_amount", "net_farmer_amount",
            "payout_completed", "payout_completed_at",
        ]
        read_only_fields = fields


# ─── Refund ───────────────────────────────────────────────────────────────────

class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Refund
        fields = [
            "id", "amount", "reason", "status",
            "provider_refund_id", "processed_at", "created_at",
        ]
        read_only_fields = fields


class InitiateRefundSerializer(serializers.Serializer):
    payment_id = serializers.UUIDField()
    amount     = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0.01)
    reason     = serializers.CharField(min_length=5, max_length=500)


# ─── Webhook ──────────────────────────────────────────────────────────────────

class WebhookLogSerializer(serializers.ModelSerializer):
    class Meta:
        model  = WebhookLog
        fields = [
            "id", "source", "payment_ref", "processed",
            "processing_error", "created_at",
        ]
        read_only_fields = fields


# ─── Payment status poll ──────────────────────────────────────────────────────

class PaymentStatusSerializer(serializers.Serializer):
    """Response returned when customer polls their payment status."""
    payment_id     = serializers.UUIDField()
    status         = serializers.CharField()
    amount         = serializers.DecimalField(max_digits=12, decimal_places=2)
    is_confirmed   = serializers.BooleanField()
    redirect_url   = serializers.URLField(allow_blank=True, allow_null=True)
    order_id       = serializers.UUIDField()
    order_status   = serializers.CharField()
