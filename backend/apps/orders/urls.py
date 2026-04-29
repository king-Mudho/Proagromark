"""apps/orders/urls.py"""
from django.urls import path
from .views import (
    CartView, CartItemView, CartPreviewView,
    CheckoutView,
    CustomerOrderListView, CustomerOrderDetailView, CustomerCancelOrderView,
    FarmerOrderListView, FarmerOrderDetailView,
    FarmerUpdateOrderStatusView, FarmerOrderNoteView,
)

urlpatterns = [
    # Cart
    path("cart/",                   CartView.as_view(),             name="cart"),
    path("cart/preview/",           CartPreviewView.as_view(),      name="cart-preview"),
    path("cart/items/<uuid:item_id>/", CartItemView.as_view(),      name="cart-item"),

    # Checkout
    path("checkout/",               CheckoutView.as_view(),         name="checkout"),

    # Customer orders
    path("my-orders/",                      CustomerOrderListView.as_view(),     name="customer-orders"),
    path("my-orders/<uuid:order_id>/",      CustomerOrderDetailView.as_view(),   name="customer-order-detail"),
    path("my-orders/<uuid:order_id>/cancel/", CustomerCancelOrderView.as_view(), name="customer-order-cancel"),

    # Farmer orders
    path("farmer-orders/",                     FarmerOrderListView.as_view(),       name="farmer-orders"),
    path("farmer-orders/<uuid:order_id>/",     FarmerOrderDetailView.as_view(),     name="farmer-order-detail"),
    path("farmer-orders/<uuid:order_id>/status/", FarmerUpdateOrderStatusView.as_view(), name="farmer-order-status"),
    path("farmer-orders/<uuid:order_id>/notes/",  FarmerOrderNoteView.as_view(),    name="farmer-order-notes"),
]
