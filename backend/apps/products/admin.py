"""apps/products/admin.py"""
from django.contrib import admin
from .models import ProductCategory, Product, ProductImage, InventoryLog, PriceHistory


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display  = ("name", "slug", "parent", "display_order", "is_active")
    list_filter   = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class ProductImageInline(admin.TabularInline):
    model  = ProductImage
    extra  = 0
    fields = ("image", "alt_text", "is_primary", "display_order")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display  = ("name", "farmer", "category", "price", "unit", "stock_quantity", "status", "rating", "is_featured")
    list_filter   = ("status", "unit", "is_organic", "is_featured")
    search_fields = ("name", "sku", "farmer__farm_name", "farmer__user__email")
    readonly_fields = ("id", "view_count", "order_count", "rating", "review_count", "created_at", "updated_at")
    inlines = [ProductImageInline]
    list_editable = ("status", "is_featured")
    fieldsets = (
        ("Core",       {"fields": ("id", "farmer", "category", "name", "description", "sku")}),
        ("Pricing",    {"fields": ("price", "compare_at_price", "unit")}),
        ("Inventory",  {"fields": ("stock_quantity", "minimum_order_quantity", "maximum_order_quantity", "low_stock_threshold")}),
        ("Status",     {"fields": ("status", "is_featured", "is_organic")}),
        ("Harvest",    {"fields": ("harvest_date", "best_before_date", "origin_location")}),
        ("Tags",       {"fields": ("tags",)}),
        ("Metrics",    {"fields": ("view_count", "order_count", "rating", "review_count")}),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )


@admin.register(InventoryLog)
class InventoryLogAdmin(admin.ModelAdmin):
    list_display  = ("product", "quantity_before", "quantity_change", "quantity_after", "reason", "created_at")
    list_filter   = ("reason",)
    search_fields = ("product__name", "reference")
    readonly_fields = ("id", "created_at")


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display  = ("product", "old_price", "new_price", "created_at")
    search_fields = ("product__name",)
    readonly_fields = ("id", "created_at")
