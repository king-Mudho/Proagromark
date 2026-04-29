"""
apps/core/health_urls.py — Health check routes.
Included by config/urls.py at /api/health/
"""

from django.urls import path
from .health import HealthCheckView, ReadinessCheckView, LivenessCheckView

urlpatterns = [
    path("",          HealthCheckView.as_view(),     name="health"),
    path("ready/",    ReadinessCheckView.as_view(),  name="health-ready"),
    path("live/",     LivenessCheckView.as_view(),   name="health-live"),
]
