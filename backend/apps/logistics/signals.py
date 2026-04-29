"""apps/logistics/signals.py"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction


@receiver(post_save, sender="orders.OrderStatusEvent")
def auto_create_delivery_on_acceptance(sender, instance, created, **kwargs):
    """
    When an order status event moves to ACCEPTED, automatically create a Delivery record.
    The Delivery starts as PENDING — admin then assigns a driver.
    """
    if created and instance.to_status == "ACCEPTED":
        transaction.on_commit(
            lambda: _create_delivery(str(instance.order_id))
        )


def _create_delivery(order_id: str):
    try:
        from apps.orders.models import Order
        from apps.logistics.services import DeliveryService
        order = Order.objects.select_related(
            "farmer", "delivery_address", "customer"
        ).get(id=order_id)
        DeliveryService.create_for_order(order)
    except Exception as e:
        import logging
        logging.getLogger("apps.logistics").error(
            "Failed to auto-create delivery for order %s: %s", order_id, e
        )
