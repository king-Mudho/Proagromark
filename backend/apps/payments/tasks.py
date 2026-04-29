"""
apps/payments/tasks.py
Background payment tasks:
  - Poll AWAITING payments for confirmation
  - Auto-cancel timed-out payments
  - Retry failed payment notifications
"""

import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger("apps.payments")


@shared_task(bind=True, max_retries=0)
def sync_pending_payments(self):
    """
    Runs every 2 minutes via Celery Beat.
    Polls all AWAITING payments that are due for a status check.
    """
    try:
        from .models import Payment, PaymentStatus
        from .services import PaymentService

        due = Payment.objects.filter(
            status__in=[PaymentStatus.AWAITING, PaymentStatus.INITIATED],
            next_poll_at__lte=timezone.now(),
            paynow_poll_url__gt="",
        ).select_related("order", "initiated_by")[:50]  # batch cap

        polled = 0
        for payment in due:
            try:
                PaymentService.poll_and_update(payment)
                polled += 1
            except Exception as e:
                logger.error("Poll failed for payment %s: %s", payment.reference, e)

        logger.info("Polled %d pending payments.", polled)
        return {"polled": polled}
    except Exception as exc:
        logger.error("sync_pending_payments task failed: %s", exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def poll_single_payment(self, payment_id: str):
    """
    Poll a single payment immediately (triggered by return URL handler).
    """
    try:
        from .models import Payment
        from .services import PaymentService
        payment = Payment.objects.select_related("order", "initiated_by").get(id=payment_id)
        PaymentService.poll_and_update(payment)
    except Exception as exc:
        logger.error("poll_single_payment failed for %s: %s", payment_id, exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def expire_stale_payments(self):
    """
    Daily task: fail payments that have been AWAITING for > 2 hours without confirmation.
    """
    try:
        from datetime import timedelta
        from .models import Payment, PaymentStatus
        from .services import PaymentService

        cutoff = timezone.now() - timedelta(hours=2)
        stale  = Payment.objects.filter(
            status__in=[PaymentStatus.AWAITING, PaymentStatus.INITIATED],
            created_at__lt=cutoff,
        )
        count = 0
        for payment in stale:
            try:
                PaymentService.fail_payment(payment, reason="Payment timed out after 2 hours.")
                count += 1
            except Exception as e:
                logger.error("Failed to expire payment %s: %s", payment.reference, e)

        logger.info("Expired %d stale payments.", count)
    except Exception as exc:
        raise self.retry(exc=exc)
