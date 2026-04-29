"""
apps/farmers/signals.py
Post-save hooks to keep farmer aggregate stats in sync.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction


@receiver(post_save, sender="orders.Order")
def update_farmer_stats_on_order(sender, instance, created, **kwargs):
    """Recalculate farmer's total_orders and total_sales_amount when an order is delivered."""
    if instance.status == "DELIVERED":
        transaction.on_commit(
            lambda: _async_update_stats.delay(str(instance.farmer_id))
        )


def _async_update_stats(farmer_id):
    """Deferred to avoid circular import — called via transaction.on_commit."""
    from .tasks import recalculate_farmer_stats
    recalculate_farmer_stats.delay(farmer_id)
