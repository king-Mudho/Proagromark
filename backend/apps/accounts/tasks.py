"""
apps/accounts/tasks.py
Background tasks for the accounts app.
"""

import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger("apps.accounts")


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def expire_otps(self):
    """
    Periodic task: mark all expired, unused OTPs as used.
    Runs every 5 minutes via Celery Beat.
    """
    try:
        from .models import OTP
        expired_count = OTP.objects.filter(
            is_used=False,
            expires_at__lt=timezone.now(),
        ).update(is_used=True)
        logger.info("Expired %d OTPs.", expired_count)
        return {"expired": expired_count}
    except Exception as exc:
        logger.error("expire_otps failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def cleanup_expired_reset_tokens(self):
    """
    Periodic task: remove password reset tokens older than 24 hours.
    """
    try:
        from .models import PasswordResetToken
        cutoff = timezone.now() - timezone.timedelta(hours=24)
        deleted_count, _ = PasswordResetToken.objects.filter(
            created_at__lt=cutoff
        ).delete()
        logger.info("Deleted %d expired password reset tokens.", deleted_count)
        return {"deleted": deleted_count}
    except Exception as exc:
        logger.error("cleanup_expired_reset_tokens failed: %s", exc)
        raise self.retry(exc=exc)
