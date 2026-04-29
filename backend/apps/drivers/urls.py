"""apps/drivers/urls.py"""
from django.urls import path
from .views import (
    DriverProfileView,
    DriverAvailabilityView,
    DriverLocationView,
    DriverDeliveryListView,
    DriverDeliveryDetailView,
    DriverUpdateDeliveryStatusView,
    DriverEarningsView,
    DriverEarningsSummaryView,
)

urlpatterns = [
    path("profile/",                              DriverProfileView.as_view(),              name="driver-profile"),
    path("availability/",                         DriverAvailabilityView.as_view(),         name="driver-availability"),
    path("location/",                             DriverLocationView.as_view(),             name="driver-location"),
    path("deliveries/",                           DriverDeliveryListView.as_view(),         name="driver-deliveries"),
    path("deliveries/<uuid:delivery_id>/",        DriverDeliveryDetailView.as_view(),       name="driver-delivery-detail"),
    path("deliveries/<uuid:delivery_id>/status/", DriverUpdateDeliveryStatusView.as_view(), name="driver-delivery-status"),
    path("earnings/",                             DriverEarningsView.as_view(),             name="driver-earnings"),
    path("earnings/summary/",                     DriverEarningsSummaryView.as_view(),      name="driver-earnings-summary"),
]
