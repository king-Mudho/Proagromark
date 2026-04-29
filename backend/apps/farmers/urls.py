from django.urls import path
from .views import (
    FarmerProfileView,
    FarmerDashboardView,
    KYCSubmitView,
    KYCStatusView,
    KYCReviewView,
    FarmerListView,
    FarmerPublicDetailView,
    BankDetailsView,
    FarmerPayoutListView,
    FarmerRatingsView,
    AcceptingOrdersView,
)

urlpatterns = [
    # Self
    path("profile/",              FarmerProfileView.as_view(),     name="farmer-profile"),
    path("dashboard/",            FarmerDashboardView.as_view(),   name="farmer-dashboard"),
    path("bank-details/",         BankDetailsView.as_view(),       name="farmer-bank-details"),
    path("payouts/",              FarmerPayoutListView.as_view(),  name="farmer-payouts"),
    path("ratings/",              FarmerRatingsView.as_view(),     name="farmer-ratings"),
    path("accepting-orders/",     AcceptingOrdersView.as_view(),   name="farmer-accepting-orders"),

    # KYC
    path("kyc/submit/",                    KYCSubmitView.as_view(),         name="farmer-kyc-submit"),
    path("kyc/status/",                    KYCStatusView.as_view(),         name="farmer-kyc-status"),
    path("kyc/<uuid:farmer_id>/review/",   KYCReviewView.as_view(),         name="farmer-kyc-review"),

    # Public
    path("",                      FarmerListView.as_view(),         name="farmer-list"),
    path("<uuid:farmer_id>/",     FarmerPublicDetailView.as_view(), name="farmer-public-detail"),
]
