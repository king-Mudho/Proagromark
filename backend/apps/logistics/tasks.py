"""
apps/logistics/tasks.py
Celery tasks for the logistics module.
"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.logistics")


@shared_task(bind=True, max_retries=3, default_retry_delay=60, queue="logistics")
def auto_assign_drivers(self):
    """
    Periodic task: find PENDING deliveries with no driver and attempt auto-assignment.
    Assigns the first available, online, verified driver.
    Production upgrade: use Google Maps Distance Matrix for nearest-driver logic.
    """
    try:
        from .models import Delivery, DeliveryStatus
        from .services import DeliveryService
        from django.contrib.auth import get_user_model

        pending = Delivery.objects.filter(
            status=DeliveryStatus.PENDING,
            driver__isnull=True,
        ).select_related("order__delivery_address")[:10]

        assigned = 0
        system_user = get_user_model().objects.filter(role="ADMIN").first()

        for delivery in pending:
            available = DeliveryService.list_available_drivers()
            if not available.exists():
                break  # No drivers online — stop iterating

            driver = available.first()
            try:
                DeliveryService.assign_driver(delivery, driver, system_user)
                assigned += 1
            except Exception as e:
                logger.warning(
                    "Auto-assign failed for delivery %s: %s",
                    delivery.id, e,
                )

        logger.info("Auto-assigned %d deliveries.", assigned)
        return {"assigned": assigned}

    except Exception as exc:
        logger.error("auto_assign_drivers failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, queue="logistics")
def cleanup_stale_locations(self):
    """
    Daily task: delete GPS location pings older than 7 days.
    Prevents DriverLocation table from growing unbounded.
    """
    try:
        from datetime import timedelta
        from django.utils import timezone
        from apps.drivers.models import DriverLocation

        cutoff = timezone.now() - timedelta(days=7)
        count, _ = DriverLocation.objects.filter(created_at__lt=cutoff).delete()
        logger.info("Deleted %d stale GPS location records.", count)
        return {"deleted": count}

    except Exception as exc:
        logger.error("cleanup_stale_locations failed: %s", exc)
        raise self.retry(exc=exc)
