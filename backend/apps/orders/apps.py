"""apps/orders/signals.py"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction


@receiver(post_save, sender="orders.Order")
def update_product_order_count(sender, instance, **kwargs):
    """Increment product order_count when order status moves to DELIVERED."""
    if instance.status == "DELIVERED":
        transaction.on_commit(lambda: _update_counts(instance))


def _update_counts(order):
    from django.db.models import F
    from apps.products.models import Product
    for item in order.items.all():
        Product.all_objects.filter(id=item.product_id).update(
            order_count=F("order_count") + 1
        )


# ─────────────────────────────────────────────────────────────────────────────

"""apps/orders/tasks.py"""
import logging
from celery import shared_task
logger = logging.getLogger("apps.orders")


@shared_task(bind=True, max_retries=3)
def auto_cancel_unpaid_orders(self):
    """Cancel PENDING orders that have no payment after 30 minutes."""
    try:
        from datetime import timedelta
        from django.utils import timezone
        from .models import Order, OrderStatus

        cutoff = timezone.now() - timedelta(minutes=30)
        stale  = Order.objects.filter(
            status=OrderStatus.PENDING,
            created_at__lt=cutoff,
        ).exclude(payment__status="PAID")

        from .services import OrderService
        cancelled = 0
        for order in stale:
            try:
                system_user = _get_system_user()
                OrderService.transition_status(
                    order=order,
                    new_status=OrderStatus.CANCELLED,
                    user=system_user,
                    note="Auto-cancelled: payment not received within 30 minutes.",
                    cancellation_reason="Payment timeout.",
                )
                cancelled += 1
            except Exception as e:
                logger.error("Failed to auto-cancel order %s: %s", order.reference, e)

        logger.info("Auto-cancelled %d unpaid orders.", cancelled)
    except Exception as exc:
        raise self.retry(exc=exc)


def _get_system_user():
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return User.objects.filter(role="ADMIN").first()


# ─────────────────────────────────────────────────────────────────────────────

"""apps/orders/apps.py"""
from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.orders"
    verbose_name = "Orders"

    def ready(self):
        import apps.orders.signals  # noqa
