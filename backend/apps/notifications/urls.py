"""apps/notifications/urls.py"""
from django.urls import path
from .views import (
    NotificationListView,
    UnreadCountView,
    MarkNotificationsReadView,
    NotificationDetailView,
)

urlpatterns = [
    path("",                       NotificationListView.as_view(),       name="notification-list"),
    path("unread-count/",          UnreadCountView.as_view(),            name="notification-unread-count"),
    path("mark-read/",             MarkNotificationsReadView.as_view(),  name="notification-mark-read"),
    path("<uuid:notification_id>/", NotificationDetailView.as_view(),    name="notification-detail"),
]
