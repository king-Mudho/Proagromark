"""
apps/orders/tasks.py
Celery tasks for the orders module.
"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.orders")


@shared_task(bind=True, max_retries=3, default_retry_delay=60, queue="orders")
def auto_cancel_unpaid_orders(self):
    """
    Runs every 30 minutes via Celery Beat.
    Cancels PENDING orders that have received no confirmed payment after 30 minutes.
    Releases reserved inventory on cancellation.
    """
    try:
        from datetime import timedelta
        from django.utils import timezone
        from .models import Order, OrderStatus
        from .services import OrderService
        from django.contrib.auth import get_user_model

        cutoff = timezone.now() - timedelta(minutes=30)

        stale = Order.objects.filter(
            status=OrderStatus.PENDING,
            created_at__lt=cutoff,
        ).exclude(
            payment__status="PAID"
        ).select_related("customer", "farmer")

        cancelled = 0
        User = get_user_model()
        system_user = User.objects.filter(role="ADMIN").first()

        for order in stale:
            try:
                OrderService.transition_status(
                    order=order,
                    new_status=OrderStatus.CANCELLED,
                    user=system_user,
                    note="Auto-cancelled: payment not received within 30 minutes.",
                    cancellation_reason="Payment timeout.",
                )
                cancelled += 1
            except Exception as e:
                logger.error(
                    "Failed to auto-cancel order %s: %s",
                    order.reference, e,
                )

        logger.info("Auto-cancelled %d unpaid orders.", cancelled)
        return {"cancelled": cancelled}

    except Exception as exc:
        logger.error("auto_cancel_unpaid_orders failed: %s", exc)
        raise self.retry(exc=exc)
