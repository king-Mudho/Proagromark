"""
apps/admin_panel/tasks.py
Celery tasks for the admin panel / analytics module.
"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.admin_panel")


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def take_daily_snapshot(self):
    """
    Called by Celery Beat at midnight every day.
    Computes all platform metrics for the previous day and upserts a DailySnapshot.
    """
    try:
        from .analytics import AnalyticsService
        snapshot = AnalyticsService.compute_daily_snapshot()
        logger.info(
            "Daily snapshot completed: %s — $%s revenue",
            snapshot.date,
            snapshot.gross_revenue,
        )
        return {"date": str(snapshot.date), "revenue": str(snapshot.gross_revenue)}
    except Exception as exc:
        logger.error("take_daily_snapshot failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2)
def seed_platform_config(self):
    """
    One-time task: seed default PlatformConfig values.
    Safe to run multiple times — uses get_or_create.
    """
    try:
        from .models import PlatformConfig

        defaults = [
            ("PLATFORM_COMMISSION_PERCENT", "10.0",                   "decimal",  "Platform commission on each order (percentage)",  True),
            ("DEFAULT_DELIVERY_FEE",        "2.00",                   "decimal",  "Default delivery fee in USD",                     True),
            ("MAINTENANCE_MODE",            "false",                  "boolean",  "Put platform in read-only maintenance mode",      False),
            ("ADVISORY_AI_ENABLED",         "false",                  "boolean",  "Enable AI-powered advisory responses (Claude)",   False),
            ("MAX_ORDER_VALUE",             "5000",                   "integer",  "Maximum allowed order value in USD",              True),
            ("MIN_WITHDRAWAL",              "10.00",                  "decimal",  "Minimum farmer withdrawal amount in USD",         True),
            ("SUPPORT_PHONE",               "+263771234567",           "string",   "Platform support phone number",                  True),
            ("SUPPORT_EMAIL",               "support@proagromark.com", "string",   "Platform support email address",                 True),
        ]

        for key, value, dtype, description, is_public in defaults:
            PlatformConfig.objects.get_or_create(
                key=key,
                defaults={
                    "value":       value,
                    "data_type":   dtype,
                    "description": description,
                    "is_public":   is_public,
                },
            )
        logger.info("Platform config seeded (%d keys).", len(defaults))

    except Exception as exc:
        logger.error("seed_platform_config failed: %s", exc)
        raise self.retry(exc=exc)
