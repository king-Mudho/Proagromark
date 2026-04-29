"""apps/logistics/tasks.py"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.logistics")


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def auto_assign_drivers(self):
    """
    Periodic task: find PENDING deliveries without a driver and attempt auto-assignment.
    Assigns the nearest available driver.
    Simple implementation — production would use Google Maps Distance Matrix API.
    """
    try:
        from .models import Delivery, DeliveryStatus
        from .services import DeliveryService

        pending = Delivery.objects.filter(
            status=DeliveryStatus.PENDING, driver__isnull=True
        ).select_related("order__delivery_address")[:10]

        assigned = 0
        for delivery in pending:
            available = DeliveryService.list_available_drivers()
            if available.exists():
                driver     = available.first()
                system_user = _get_system_user()
                try:
                    DeliveryService.assign_driver(delivery, driver, system_user)
                    assigned += 1
                except Exception as e:
                    logger.warning("Auto-assign failed for delivery %s: %s", delivery.id, e)

        logger.info("Auto-assigned %d deliveries.", assigned)
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2)
def cleanup_stale_locations(self):
    """Daily: delete GPS pings older than 7 days."""
    try:
        from datetime import timedelta
        from django.utils import timezone
        from apps.drivers.models import DriverLocation

        cutoff = timezone.now() - timedelta(days=7)
        count, _ = DriverLocation.objects.filter(created_at__lt=cutoff).delete()
        logger.info("Deleted %d stale location records.", count)
    except Exception as exc:
        raise self.retry(exc=exc)


def _get_system_user():
    from django.contrib.auth import get_user_model
    return get_user_model().objects.filter(role="ADMIN").first()


# ─────────────────────────────────────────────────────────────────────────────

"""apps/logistics/apps.py"""
from django.apps import AppConfig


class LogisticsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.logistics"
    verbose_name = "Logistics"

    def ready(self):
        import apps.logistics.signals  # noqa
