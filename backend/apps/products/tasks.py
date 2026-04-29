"""apps/products/tasks.py"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.products")


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def recalculate_product_rating(self, product_id: str):
    try:
        from django.db.models import Avg, Count
        from .models import Product
        from apps.customers.models import ProductReview

        product = Product.all_objects.get(id=product_id)
        result  = ProductReview.objects.filter(product=product).aggregate(
            avg=Avg("score"), count=Count("id")
        )
        product.rating       = result["avg"] or 0
        product.review_count = result["count"] or 0
        product.save(update_fields=["rating", "review_count"])
        logger.info("Rating recalculated for product %s: %.2f (%d reviews)", product_id, product.rating, product.review_count)
    except Exception as exc:
        logger.error("recalculate_product_rating failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3)
def increment_product_view(self, product_id: str):
    try:
        from django.db.models import F
        from .models import Product
        Product.all_objects.filter(id=product_id).update(view_count=F("view_count") + 1)
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def auto_archive_out_of_stock_products(self):
    """Daily task: auto-archive products that have been out-of-stock > 30 days."""
    try:
        from datetime import timedelta
        from django.utils import timezone
        from .models import Product, ProductStatus

        cutoff = timezone.now() - timedelta(days=30)
        count  = Product.objects.filter(
            status=ProductStatus.OUT_OF_STOCK,
            updated_at__lt=cutoff,
        ).update(status=ProductStatus.ARCHIVED)
        logger.info("Auto-archived %d long-running out-of-stock products.", count)
    except Exception as exc:
        raise self.retry(exc=exc)
