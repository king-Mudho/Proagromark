"""
apps/core/health.py
Health check endpoint for load balancers, Docker health checks, and uptime monitoring.
Returns JSON with component statuses.
"""

import time
from django.http import JsonResponse
from django.views import View
from django.db import connection, DatabaseError
from django.core.cache import cache


class HealthCheckView(View):
    """
    GET /api/health/
    Returns 200 if all critical components are healthy.
    Returns 503 if any critical component is degraded.
    """

    def get(self, request):
        start_time = time.monotonic()
        checks     = {}
        is_healthy = True

        # ── Database ────────────────────────────────────────────────────────
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = {"status": "ok"}
        except DatabaseError as e:
            checks["database"] = {"status": "error", "detail": str(e)}
            is_healthy = False

        # ── Redis / Cache ───────────────────────────────────────────────────
        try:
            cache_key = "_health_check_probe"
            cache.set(cache_key, "1", timeout=5)
            if cache.get(cache_key) == "1":
                checks["cache"] = {"status": "ok"}
            else:
                checks["cache"] = {"status": "degraded"}
                is_healthy = False
        except Exception as e:
            checks["cache"] = {"status": "error", "detail": str(e)}
            is_healthy = False

        # ── Celery (check broker connection) ────────────────────────────────
        try:
            from celery.app.control import Control
            from config.celery import app as celery_app
            inspector = celery_app.control.inspect(timeout=1.0)
            ping      = inspector.ping()
            if ping:
                checks["celery"] = {"status": "ok", "workers": len(ping)}
            else:
                checks["celery"] = {"status": "no_workers"}
                # Not critical — workers might be starting
        except Exception as e:
            checks["celery"] = {"status": "unavailable"}

        # ── S3 (non-critical — just check config) ───────────────────────────
        try:
            from django.conf import settings
            if settings.AWS_ACCESS_KEY_ID:
                checks["storage"] = {"status": "configured"}
            else:
                checks["storage"] = {"status": "local"}
        except Exception:
            checks["storage"] = {"status": "unknown"}

        duration_ms = round((time.monotonic() - start_time) * 1000, 2)

        response = {
            "status":      "healthy" if is_healthy else "degraded",
            "checks":      checks,
            "duration_ms": duration_ms,
            "version":     "1.0.0",
        }

        status_code = 200 if is_healthy else 503
        return JsonResponse(response, status=status_code)


class ReadinessCheckView(View):
    """Kubernetes-style readiness probe — is the app ready to serve traffic?"""

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return JsonResponse({"ready": True}, status=200)
        except Exception:
            return JsonResponse({"ready": False, "reason": "database_unavailable"}, status=503)


class LivenessCheckView(View):
    """Kubernetes-style liveness probe — is the process alive?"""

    def get(self, request):
        return JsonResponse({"alive": True}, status=200)
