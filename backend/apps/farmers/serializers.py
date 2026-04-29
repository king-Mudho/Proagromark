"""
apps/farmers/serializers.py
All farmer-facing serializers. Strict field exposure — no cross-tenant data leaks.
"""

from rest_framework import serializers
from apps.accounts.serializers import UserSerializer
from .models import FarmerProfile, FarmerBankDetails, FarmerRating, FarmerPayout


# ─── Public Farmer Snapshot ───────────────────────────────────────────────────

class FarmerPublicSerializer(serializers.ModelSerializer):
    """Minimal read-only view for customers browsing the marketplace."""
    display_name = serializers.CharField(source="display_name", read_only=True)
    farm_image   = serializers.ImageField(read_only=True)

    class Meta:
        model  = FarmerProfile
        fields = [
            "id", "display_name", "farm_name", "farm_description",
            "farm_location", "province", "farm_image",
            "rating", "rating_count", "total_products",
            "is_accepting_orders",
        ]
        read_only_fields = fields


# ─── Farmer Full Profile (self-view) ──────────────────────────────────────────

class FarmerProfileSerializer(serializers.ModelSerializer):
    user         = UserSerializer(read_only=True)
    display_name = serializers.CharField(source="display_name", read_only=True)
    is_approved  = serializers.BooleanField(read_only=True)

    class Meta:
        model  = FarmerProfile
        fields = [
            "id", "user", "display_name",
            "farm_name", "farm_description", "farm_location",
            "province", "farm_size_hectares", "farm_image",
            "kyc_status", "kyc_rejection_reason",
            "total_products", "total_orders", "total_sales_amount",
            "rating", "rating_count",
            "is_accepting_orders", "is_approved",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "user", "kyc_status", "kyc_rejection_reason",
            "total_products", "total_orders", "total_sales_amount",
            "rating", "rating_count", "is_approved",
            "created_at", "updated_at",
        ]


# ─── Profile Update ───────────────────────────────────────────────────────────

class FarmerProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FarmerProfile
        fields = [
            "farm_name", "farm_description", "farm_location",
            "province", "farm_size_hectares", "farm_image",
            "is_accepting_orders",
        ]

    def validate_farm_image(self, value):
        if value and value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("Farm image must be less than 10MB.")
        return value


# ─── KYC Submission ───────────────────────────────────────────────────────────

class KYCSubmitSerializer(serializers.Serializer):
    id_document_type  = serializers.ChoiceField(choices=[
        "NATIONAL_ID", "PASSPORT", "DRIVERS_LICENSE"
    ])
    id_document       = serializers.FileField()
    business_registration = serializers.FileField(required=False, allow_null=True)

    def validate_id_document(self, value):
        allowed = ["application/pdf", "image/jpeg", "image/png"]
        if value.content_type not in allowed:
            raise serializers.ValidationError("ID document must be a PDF or image (JPEG/PNG).")
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("File must be under 10MB.")
        return value

    def validate_business_registration(self, value):
        if value:
            if value.content_type not in ["application/pdf", "image/jpeg", "image/png"]:
                raise serializers.ValidationError("Business registration must be PDF or image.")
            if value.size > 10 * 1024 * 1024:
                raise serializers.ValidationError("File must be under 10MB.")
        return value


# ─── KYC Admin Review ─────────────────────────────────────────────────────────

class KYCReviewSerializer(serializers.Serializer):
    action           = serializers.ChoiceField(choices=["APPROVE", "REJECT"])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["action"] == "REJECT" and not attrs.get("rejection_reason"):
            raise serializers.ValidationError(
                {"rejection_reason": "A rejection reason is required when rejecting a KYC submission."}
            )
        return attrs


# ─── Bank Details ─────────────────────────────────────────────────────────────

class BankDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FarmerBankDetails
        fields = [
            "id", "bank_name", "account_name", "account_number",
            "branch_code", "ecocash_number", "onemoney_number",
            "is_verified", "created_at",
        ]
        read_only_fields = ["id", "is_verified", "created_at"]

    def validate_account_number(self, value: str) -> str:
        cleaned = value.replace(" ", "").replace("-", "")
        if not cleaned.isdigit():
            raise serializers.ValidationError("Account number must contain only digits.")
        if len(cleaned) < 8 or len(cleaned) > 20:
            raise serializers.ValidationError("Account number must be 8–20 digits.")
        return cleaned


# ─── Farmer Ratings ───────────────────────────────────────────────────────────

class FarmerRatingSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()

    class Meta:
        model  = FarmerRating
        fields = ["id", "score", "review", "customer_name", "created_at"]
        read_only_fields = fields

    def get_customer_name(self, obj) -> str:
        return obj.customer.full_name


# ─── Farmer Payout ────────────────────────────────────────────────────────────

class FarmerPayoutSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FarmerPayout
        fields = [
            "id", "amount", "commission_deducted", "net_amount",
            "status", "reference", "period_start", "period_end",
            "notes", "processed_at", "created_at",
        ]
        read_only_fields = fields


# ─── Dashboard Stats ──────────────────────────────────────────────────────────

class FarmerDashboardSerializer(serializers.Serializer):
    total_products        = serializers.IntegerField()
    active_products       = serializers.IntegerField()
    total_orders          = serializers.IntegerField()
    pending_orders        = serializers.IntegerField()
    total_revenue         = serializers.DecimalField(max_digits=14, decimal_places=2)
    pending_payout        = serializers.DecimalField(max_digits=14, decimal_places=2)
    rating                = serializers.DecimalField(max_digits=3, decimal_places=2)
    rating_count          = serializers.IntegerField()
    revenue_last_30_days  = serializers.DecimalField(max_digits=14, decimal_places=2)
    orders_last_30_days   = serializers.IntegerField()
    kyc_status            = serializers.CharField()
