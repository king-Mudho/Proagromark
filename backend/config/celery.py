"""
config/celery.py
Proagromark Celery application configuration.
All periodic tasks (Beat schedule) are registered here.
"""

import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("proagromark")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# ─── Queue Routing ────────────────────────────────────────────────────────────
app.conf.task_routes = {
    "apps.payments.tasks.*":      {"queue": "payments"},
    "apps.notifications.tasks.*": {"queue": "notifications"},
    "apps.logistics.tasks.*":     {"queue": "logistics"},
    "apps.orders.tasks.*":        {"queue": "orders"},
    "apps.advisory.tasks.*":      {"queue": "default"},
    "apps.admin_panel.tasks.*":   {"queue": "default"},
    "apps.products.tasks.*":      {"queue": "default"},
    "apps.accounts.tasks.*":      {"queue": "notifications"},
}

# ─── Periodic Beat Schedule ───────────────────────────────────────────────────
app.conf.beat_schedule = {

    # ── Payments ──────────────────────────────────────────────────────────────
    "sync-pending-payments-every-2-minutes": {
        "task":     "apps.payments.tasks.sync_pending_payments",
        "schedule": crontab(minute="*/2"),
        "options":  {"queue": "payments"},
    },
    "expire-stale-payments-daily": {
        "task":     "apps.payments.tasks.expire_stale_payments",
        "schedule": crontab(hour=3, minute=30),
        "options":  {"queue": "payments"},
    },

    # ── Orders ────────────────────────────────────────────────────────────────
    "auto-cancel-unpaid-orders-every-30-minutes": {
        "task":     "apps.orders.tasks.auto_cancel_unpaid_orders",
        "schedule": crontab(minute="*/30"),
        "options":  {"queue": "orders"},
    },

    # ── Notifications ─────────────────────────────────────────────────────────
    "retry-failed-notifications-every-10-minutes": {
        "task":     "apps.notifications.tasks.retry_failed_notifications",
        "schedule": crontab(minute="*/10"),
        "options":  {"queue": "notifications"},
    },

    # ── Logistics ─────────────────────────────────────────────────────────────
    "cleanup-stale-gps-locations-daily": {
        "task":     "apps.logistics.tasks.cleanup_stale_locations",
        "schedule": crontab(hour=2, minute=0),
        "options":  {"queue": "logistics"},
    },

    # ── Products ──────────────────────────────────────────────────────────────
    "auto-archive-out-of-stock-products-daily": {
        "task":     "apps.products.tasks.auto_archive_out_of_stock_products",
        "schedule": crontab(hour=1, minute=0),
        "options":  {"queue": "default"},
    },

    # ── Analytics ─────────────────────────────────────────────────────────────
    "daily-analytics-snapshot": {
        "task":     "apps.admin_panel.tasks.take_daily_snapshot",
        "schedule": crontab(hour=0, minute=5),   # 00:05 gives DB writes time to settle
        "options":  {"queue": "default"},
    },
}

app.conf.beat_scheduler = "django_celery_beat.schedulers:DatabaseScheduler"


@app.task(bind=True)
def debug_task(self):
    print(f"Request: {self.request!r}")
