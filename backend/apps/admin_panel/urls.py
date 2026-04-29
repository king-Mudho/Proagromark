"""apps/admin_panel/urls.py"""
from django.urls import path
from .views import (
    AdminDashboardView,
    AdminKPILiveView,
    RevenueChartView,
    TopFarmersView,
    TopProductsView,
    UserGrowthView,
    RevenueByProvinceView,
    KYCPipelineView,
    SnapshotListView,
    AdminUserListView,
    AdminUserDetailView,
    PlatformConfigListView,
    PlatformConfigDetailView,
    PublicConfigView,
    AdminActionLogView,
    AdminOrderListView,
    AdminOrderDetailView,
)

urlpatterns = [
    # Dashboard
    path("dashboard/",         AdminDashboardView.as_view(),      name="admin-dashboard"),
    path("dashboard/live/",    AdminKPILiveView.as_view(),        name="admin-dashboard-live"),

    # Analytics
    path("analytics/revenue/",       RevenueChartView.as_view(),      name="admin-revenue-chart"),
    path("analytics/top-farmers/",   TopFarmersView.as_view(),         name="admin-top-farmers"),
    path("analytics/top-products/",  TopProductsView.as_view(),        name="admin-top-products"),
    path("analytics/user-growth/",   UserGrowthView.as_view(),         name="admin-user-growth"),
    path("analytics/by-province/",   RevenueByProvinceView.as_view(),  name="admin-by-province"),
    path("analytics/kyc-pipeline/",  KYCPipelineView.as_view(),        name="admin-kyc-pipeline"),
    path("analytics/snapshots/",     SnapshotListView.as_view(),       name="admin-snapshots"),

    # Platform-wide orders (admin view — unscoped)
    path("orders/",                  AdminOrderListView.as_view(),     name="admin-orders"),
    path("orders/<uuid:order_id>/",  AdminOrderDetailView.as_view(),   name="admin-order-detail"),

    # User management
    path("users/",                   AdminUserListView.as_view(),      name="admin-users"),
    path("users/<uuid:user_id>/",    AdminUserDetailView.as_view(),    name="admin-user-detail"),

    # Platform Config
    path("config/",                  PlatformConfigListView.as_view(), name="admin-config-list"),
    path("config/public/",           PublicConfigView.as_view(),       name="public-config"),
    path("config/<str:key>/",        PlatformConfigDetailView.as_view(), name="admin-config-detail"),

    # Audit
    path("audit-log/",               AdminActionLogView.as_view(),     name="admin-audit-log"),
]
