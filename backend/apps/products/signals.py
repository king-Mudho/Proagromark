"""apps/products/signals.py"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db import transaction


@receiver(post_save, sender="customers.ProductReview")
def update_product_rating_on_review(sender, instance, created, **kwargs):
    if created:
        transaction.on_commit(
            lambda: _trigger_rating_update(str(instance.product_id))
        )


def _trigger_rating_update(product_id: str):
    from apps.products.tasks import recalculate_product_rating
    recalculate_product_rating.delay(product_id)
