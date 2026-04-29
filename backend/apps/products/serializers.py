"""
apps/products/serializers.py
All product serializers. Strict field exposure — no cross-tenant leaks.
"""

from decimal import Decimal
from rest_framework import serializers
from apps.farmers.serializers import FarmerPublicSerializer
from .models import (
    Product, ProductCategory, ProductImage,
    InventoryLog, PriceHistory, ProductUnit, ProductStatus,
)


# ─── Category ─────────────────────────────────────────────────────────────────

class ProductCategorySerializer(serializers.ModelSerializer):
    children_count = serializers.SerializerMethodField()

    class Meta:
        model  = ProductCategory
        fields = [
            "id", "name", "slug", "description",
            "icon", "image", "parent", "display_order",
            "children_count",
        ]
        read_only_fields = ["id", "slug", "children_count"]

    def get_children_count(self, obj) -> int:
        return obj.children.filter(is_active=True).count()


class ProductCategoryNestedSerializer(serializers.ModelSerializer):
    """Lightweight — for embedding inside Product."""
    class Meta:
        model  = ProductCategory
        fields = ["id", "name", "slug", "icon"]
        read_only_fields = fields


# ─── Product Image ─────────────────────────────────────────────────────────────

class ProductImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model  = ProductImage
        fields = ["id", "image_url", "alt_text", "is_primary", "display_order"]
        read_only_fields = ["id", "image_url"]

    def get_image_url(self, obj) -> str | None:
        request = self.context.get("request")
        if obj.image and hasattr(obj.image, "url"):
            url = obj.image.url
            return request.build_absolute_uri(url) if request else url
        return None


# ─── Product List (lightweight) ───────────────────────────────────────────────

class ProductListSerializer(serializers.ModelSerializer):
    """Used in list views, wishlist, search results — minimal payload."""
    primary_image   = serializers.SerializerMethodField()
    farmer_name     = serializers.SerializerMethodField()
    farmer_id       = serializers.SerializerMethodField()
    category_name   = serializers.SerializerMethodField()
    discount_percent = serializers.IntegerField(read_only=True)
    is_in_stock     = serializers.BooleanField(read_only=True)

    class Meta:
        model  = Product
        fields = [
            "id", "name", "price", "compare_at_price", "discount_percent",
            "unit", "stock_quantity", "minimum_order_quantity",
            "status", "primary_image",
            "farmer_id", "farmer_name", "category_name",
            "rating", "review_count",
            "is_in_stock", "is_organic", "is_featured",
            "tags", "created_at",
        ]
        read_only_fields = fields

    def get_primary_image(self, obj) -> dict | None:
        img = obj.primary_image
        if img:
            return ProductImageSerializer(img, context=self.context).data
        return None

    def get_farmer_name(self, obj) -> str:
        return obj.farmer.display_name

    def get_farmer_id(self, obj) -> str:
        return str(obj.farmer.id)

    def get_category_name(self, obj) -> str | None:
        return obj.category.name if obj.category else None


# ─── Product Detail (full) ────────────────────────────────────────────────────

class ProductDetailSerializer(serializers.ModelSerializer):
    images          = ProductImageSerializer(many=True, read_only=True, source="images.all")
    farmer          = FarmerPublicSerializer(read_only=True)
    category        = ProductCategoryNestedSerializer(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    is_in_stock     = serializers.BooleanField(read_only=True)
    is_low_stock    = serializers.BooleanField(read_only=True)

    class Meta:
        model  = Product
        fields = [
            "id", "name", "description", "sku",
            "price", "compare_at_price", "discount_percent",
            "unit", "stock_quantity", "minimum_order_quantity", "maximum_order_quantity",
            "status",
            "images", "farmer", "category",
            "rating", "review_count", "view_count", "order_count",
            "is_in_stock", "is_low_stock", "is_organic", "is_featured",
            "tags",
            "harvest_date", "best_before_date", "origin_location",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


# ─── Product Create / Update (farmer) ─────────────────────────────────────────

class ProductCreateSerializer(serializers.ModelSerializer):
    category_id = serializers.UUIDField(required=False, allow_null=True)

    class Meta:
        model  = Product
        fields = [
            "name", "description", "sku",
            "price", "compare_at_price",
            "unit", "stock_quantity",
            "minimum_order_quantity", "maximum_order_quantity",
            "low_stock_threshold",
            "category_id",
            "tags", "is_organic",
            "harvest_date", "best_before_date", "origin_location",
        ]

    def validate_price(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate_minimum_order_quantity(self, value: int) -> int:
        if value < 1:
            raise serializers.ValidationError("Minimum order quantity must be at least 1.")
        return value

    def validate(self, attrs):
        min_q = attrs.get("minimum_order_quantity", 1)
        max_q = attrs.get("maximum_order_quantity")
        if max_q and max_q < min_q:
            raise serializers.ValidationError({
                "maximum_order_quantity": "Maximum must be >= minimum order quantity."
            })
        if attrs.get("compare_at_price") and attrs["compare_at_price"] <= attrs.get("price", 0):
            raise serializers.ValidationError({
                "compare_at_price": "Compare-at price must be greater than current price."
            })
        return attrs

    def validate_tags(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Tags must be a list.")
        cleaned = [str(t).strip().lower() for t in value if str(t).strip()]
        if len(cleaned) > 10:
            raise serializers.ValidationError("Maximum 10 tags allowed.")
        return cleaned


class ProductUpdateSerializer(ProductCreateSerializer):
    """Same fields as create, all optional for partial update."""
    pass


# ─── Product Status Update ────────────────────────────────────────────────────

class ProductStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ProductStatus.choices)

    def validate_status(self, value):
        # Prevent direct transition to ARCHIVED if product has active orders
        if value == ProductStatus.ARCHIVED:
            product = self.context.get("product")
            if product:
                from apps.orders.models import Order
                active_orders = Order.objects.filter(
                    items__product=product,
                    status__in=["PENDING", "ACCEPTED", "PROCESSING", "READY", "DISPATCHED"],
                ).exists()
                if active_orders:
                    raise serializers.ValidationError(
                        "Cannot archive a product with active orders."
                    )
        return value


# ─── Image Upload ─────────────────────────────────────────────────────────────

class ProductImageUploadSerializer(serializers.Serializer):
    image         = serializers.ImageField()
    alt_text      = serializers.CharField(max_length=200, required=False, allow_blank=True)
    is_primary    = serializers.BooleanField(default=False)
    display_order = serializers.IntegerField(default=0)

    def validate_image(self, value):
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("Image must be under 10MB.")
        if not value.content_type.startswith("image/"):
            raise serializers.ValidationError("Only image files are accepted.")
        return value


# ─── Inventory Adjustment ─────────────────────────────────────────────────────

class InventoryAdjustSerializer(serializers.Serializer):
    quantity_change = serializers.IntegerField()
    reason          = serializers.ChoiceField(choices=InventoryLog.ChangeReason.choices)
    notes           = serializers.CharField(required=False, allow_blank=True)
    reference       = serializers.CharField(required=False, allow_blank=True, max_length=50)

    def validate_quantity_change(self, value: int) -> int:
        if value == 0:
            raise serializers.ValidationError("Quantity change cannot be zero.")
        return value


# ─── Inventory Log Read ────────────────────────────────────────────────────────

class InventoryLogSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = InventoryLog
        fields = [
            "id", "quantity_before", "quantity_change", "quantity_after",
            "reason", "reference", "notes", "changed_by_name", "created_at",
        ]
        read_only_fields = fields

    def get_changed_by_name(self, obj) -> str | None:
        return obj.created_by.full_name if obj.created_by else None


# ─── Price History ─────────────────────────────────────────────────────────────

class PriceHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()
    change_direction = serializers.SerializerMethodField()

    class Meta:
        model  = PriceHistory
        fields = [
            "id", "old_price", "new_price",
            "change_direction", "changed_by_name", "created_at",
        ]
        read_only_fields = fields

    def get_changed_by_name(self, obj) -> str | None:
        return obj.changed_by.full_name if obj.changed_by else None

    def get_change_direction(self, obj) -> str:
        if obj.new_price > obj.old_price:
            return "increase"
        elif obj.new_price < obj.old_price:
            return "decrease"
        return "unchanged"


# ─── Search / Filter ──────────────────────────────────────────────────────────

class ProductFilterSerializer(serializers.Serializer):
    """Query param validation for marketplace product search."""
    search      = serializers.CharField(required=False, allow_blank=True)
    category    = serializers.SlugField(required=False)
    farmer_id   = serializers.UUIDField(required=False)
    min_price   = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    max_price   = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    unit        = serializers.ChoiceField(choices=ProductUnit.choices, required=False)
    is_organic  = serializers.BooleanField(required=False)
    is_featured = serializers.BooleanField(required=False)
    in_stock    = serializers.BooleanField(required=False)
    province    = serializers.CharField(required=False)
    ordering    = serializers.ChoiceField(
        choices=["price", "-price", "rating", "-rating", "-created_at", "name"],
        required=False,
        default="-created_at",
    )
