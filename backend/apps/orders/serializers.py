"""
apps/orders/serializers.py
All order and cart serializers. Strict financial field types.
"""

from decimal import Decimal
from rest_framework import serializers
from apps.accounts.serializers import UserSerializer, AddressSerializer
from apps.products.serializers import ProductListSerializer
from apps.farmers.serializers import FarmerPublicSerializer
from .models import Cart, CartItem, Order, OrderItem, OrderStatusEvent, OrderNote


# ─── Cart ──────────────────────────────────────────────────────────────────────

class CartItemSerializer(serializers.ModelSerializer):
    product  = ProductListSerializer(read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model  = CartItem
        fields = ["id", "product", "quantity", "subtotal"]
        read_only_fields = ["id", "subtotal", "product"]


class CartSerializer(serializers.ModelSerializer):
    items      = CartItemSerializer(many=True, read_only=True, source="items.filter")
    total      = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    item_count = serializers.IntegerField(read_only=True)

    class Meta:
        model  = Cart
        fields = ["id", "items", "total", "item_count", "notes"]
        read_only_fields = ["id", "total", "item_count"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Override items source to only return active items
        active_items = instance.items.filter(is_active=True, deleted_at__isnull=True)
        data["items"] = CartItemSerializer(
            active_items, many=True, context=self.context
        ).data
        return data


class CartAddItemSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    quantity   = serializers.IntegerField(min_value=1)


class CartUpdateItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


# ─── Checkout ─────────────────────────────────────────────────────────────────

class CheckoutSerializer(serializers.Serializer):
    delivery_address_id = serializers.UUIDField()
    delivery_notes      = serializers.CharField(required=False, allow_blank=True, max_length=500)
    notes               = serializers.CharField(required=False, allow_blank=True, max_length=500)


class CheckoutPreviewSerializer(serializers.Serializer):
    """Returns calculated totals before the customer confirms checkout."""
    items          = CartItemSerializer(many=True)
    gross_amount   = serializers.DecimalField(max_digits=12, decimal_places=2)
    delivery_fee   = serializers.DecimalField(max_digits=8,  decimal_places=2)
    total_amount   = serializers.DecimalField(max_digits=12, decimal_places=2)
    commission_percent = serializers.DecimalField(max_digits=5, decimal_places=2)


# ─── Order Item ───────────────────────────────────────────────────────────────

class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(source="product.id", read_only=True)

    class Meta:
        model  = OrderItem
        fields = [
            "id", "product_id", "product_name", "unit",
            "unit_price", "quantity", "subtotal",
        ]
        read_only_fields = fields


# ─── Order Status Event ───────────────────────────────────────────────────────

class OrderStatusEventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = OrderStatusEvent
        fields = ["id", "from_status", "to_status", "note", "created_by_name", "created_at"]
        read_only_fields = fields

    def get_created_by_name(self, obj) -> str | None:
        return obj.created_by.full_name if obj.created_by else "System"


# ─── Order List (lightweight) ─────────────────────────────────────────────────

class OrderListSerializer(serializers.ModelSerializer):
    item_count   = serializers.SerializerMethodField()
    farmer_name  = serializers.CharField(source="farmer.display_name", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name",  read_only=True)

    class Meta:
        model  = Order
        fields = [
            "id", "reference", "status",
            "farmer_name", "customer_name",
            "total_amount", "item_count",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_item_count(self, obj) -> int:
        return obj.items.count()


# ─── Order Detail (full) ──────────────────────────────────────────────────────

class OrderDetailSerializer(serializers.ModelSerializer):
    items            = OrderItemSerializer(many=True, read_only=True)
    status_events    = OrderStatusEventSerializer(many=True, read_only=True)
    farmer           = FarmerPublicSerializer(read_only=True)
    customer         = UserSerializer(read_only=True)
    delivery_address = AddressSerializer(read_only=True)

    class Meta:
        model  = Order
        fields = [
            "id", "reference", "status",
            "customer", "farmer",
            "items", "status_events",
            "delivery_address", "delivery_notes",
            "gross_amount", "delivery_fee", "discount_amount", "total_amount",
            "commission_percent", "commission_amount", "net_amount",
            "accepted_at", "dispatched_at", "delivered_at", "cancelled_at",
            "cancellation_reason",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


# ─── Order Status Update ──────────────────────────────────────────────────────

class OrderStatusUpdateSerializer(serializers.Serializer):
    status              = serializers.ChoiceField(choices=[
        "ACCEPTED", "PROCESSING", "READY", "DISPATCHED",
        "DELIVERED", "REJECTED", "CANCELLED",
    ])
    note                = serializers.CharField(required=False, allow_blank=True, max_length=500)
    cancellation_reason = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, attrs):
        if attrs["status"] in ("REJECTED", "CANCELLED") and not attrs.get("cancellation_reason") and not attrs.get("note"):
            raise serializers.ValidationError(
                "A reason is required when rejecting or cancelling an order."
            )
        return attrs


# ─── Order Note ───────────────────────────────────────────────────────────────

class OrderNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model  = OrderNote
        fields = ["id", "body", "is_visible_to_customer", "author_name", "created_at"]
        read_only_fields = ["id", "author_name", "created_at"]

    def get_author_name(self, obj) -> str | None:
        return obj.author.full_name if obj.author else None


class CreateOrderNoteSerializer(serializers.Serializer):
    body                    = serializers.CharField(min_length=1, max_length=1000)
    is_visible_to_customer  = serializers.BooleanField(default=False)
