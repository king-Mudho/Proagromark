"""
apps/products/urls.py
All product routes under /api/v1/products/
"""

from django.urls import path
from .views import (
    CategoryListView,
    ProductMarketplaceListView,
    ProductPublicDetailView,
    FeaturedProductsView,
    FarmerProductListCreateView,
    FarmerProductDetailView,
    ProductSetStatusView,
    ProductImageListView,
    ProductImageDetailView,
    ProductImageSetPrimaryView,
    InventoryAdjustView,
    InventoryLogListView,
    PriceHistoryListView,
)

urlpatterns = [
    # ─── Categories ───────────────────────────────────────────────────────────
    path("categories/",               CategoryListView.as_view(),             name="product-categories"),

    # ─── Marketplace (public) ─────────────────────────────────────────────────
    path("",                          ProductMarketplaceListView.as_view(),   name="product-marketplace"),
    path("featured/",                 FeaturedProductsView.as_view(),         name="product-featured"),
    path("<uuid:product_id>/",        ProductPublicDetailView.as_view(),      name="product-public-detail"),

    # ─── Farmer CRUD ──────────────────────────────────────────────────────────
    path("mine/",                     FarmerProductListCreateView.as_view(),  name="product-farmer-list-create"),
    path("mine/<uuid:product_id>/",   FarmerProductDetailView.as_view(),      name="product-farmer-detail"),
    path("mine/<uuid:product_id>/status/", ProductSetStatusView.as_view(),    name="product-set-status"),

    # ─── Images ───────────────────────────────────────────────────────────────
    path("mine/<uuid:product_id>/images/",
         ProductImageListView.as_view(),                                       name="product-images"),
    path("mine/<uuid:product_id>/images/<uuid:image_id>/",
         ProductImageDetailView.as_view(),                                     name="product-image-detail"),
    path("mine/<uuid:product_id>/images/<uuid:image_id>/set-primary/",
         ProductImageSetPrimaryView.as_view(),                                 name="product-image-set-primary"),

    # ─── Inventory ────────────────────────────────────────────────────────────
    path("mine/<uuid:product_id>/inventory/adjust/",
         InventoryAdjustView.as_view(),                                        name="product-inventory-adjust"),
    path("mine/<uuid:product_id>/inventory/logs/",
         InventoryLogListView.as_view(),                                       name="product-inventory-logs"),

    # ─── Price History ────────────────────────────────────────────────────────
    path("mine/<uuid:product_id>/price-history/",
         PriceHistoryListView.as_view(),                                       name="product-price-history"),
]
