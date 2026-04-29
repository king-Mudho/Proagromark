"""
apps/customers/serializers.py
"""

from rest_framework import serializers
from apps.accounts.serializers import UserSerializer
from .models import CustomerProfile, WishlistItem, SearchHistory, ProductReview


class CustomerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model  = CustomerProfile
        fields = [
            "id", "user", "preferred_province", "preferred_categories",
            "total_orders", "total_spent", "loyalty_points", "created_at",
        ]
        read_only_fields = ["id", "user", "total_orders", "total_spent", "loyalty_points", "created_at"]


class CustomerProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model  = CustomerProfile
        fields = ["preferred_province", "preferred_categories"]


class WishlistItemSerializer(serializers.ModelSerializer):
    product = serializers.SerializerMethodField()

    class Meta:
        model  = WishlistItem
        fields = ["id", "product", "created_at"]
        read_only_fields = fields

    def get_product(self, obj):
        from apps.products.serializers import ProductListSerializer
        return ProductListSerializer(obj.product).data


class WishlistToggleSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()


class SearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model  = SearchHistory
        fields = ["id", "query", "result_count", "created_at"]
        read_only_fields = fields


class ProductReviewSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()

    class Meta:
        model  = ProductReview
        fields = [
            "id", "product", "order", "score", "title",
            "body", "customer_name", "is_verified_purchase", "created_at",
        ]
        read_only_fields = ["id", "customer_name", "is_verified_purchase", "created_at"]

    def get_customer_name(self, obj) -> str:
        return obj.customer.full_name


class CreateReviewSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    order_id   = serializers.UUIDField()
    score      = serializers.IntegerField(min_value=1, max_value=5)
    title      = serializers.CharField(max_length=150, required=False, allow_blank=True)
    body       = serializers.CharField(required=False, allow_blank=True)
