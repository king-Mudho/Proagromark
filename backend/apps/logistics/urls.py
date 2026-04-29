"""apps/logistics/urls.py"""
from django.urls import path
from .views import (
    AdminDeliveryListView,
    AdminDeliveryDetailView,
    AssignDriverView,
    ReassignDriverView,
    AvailableDriversView,
    DeliveryTrackingView,
    DeliveryZoneListView,
)

urlpatterns = [
    # Admin
    path("",                                    AdminDeliveryListView.as_view(),  name="logistics-list"),
    path("<uuid:delivery_id>/",                 AdminDeliveryDetailView.as_view(), name="logistics-detail"),
    path("<uuid:delivery_id>/assign/",          AssignDriverView.as_view(),        name="logistics-assign"),
    path("<uuid:delivery_id>/reassign/",        ReassignDriverView.as_view(),      name="logistics-reassign"),
    path("available-drivers/",                  AvailableDriversView.as_view(),    name="logistics-available-drivers"),

    # Customer tracking
    path("track/<uuid:order_id>/",              DeliveryTrackingView.as_view(),    name="logistics-track"),

    # Zones
    path("zones/",                              DeliveryZoneListView.as_view(),    name="logistics-zones"),
]
