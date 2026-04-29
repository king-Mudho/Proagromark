"""
apps/farmers/tasks.py
Background tasks: stats recalculation, KYC reminders.
"""

import logging
from celery import shared_task

logger = logging.getLogger("apps.farmers")


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def recalculate_farmer_stats(self, farmer_id: str):
    """Recalculate total_orders, total_sales_amount for a farmer after a delivered order."""
    try:
        from .models import FarmerProfile
        from .services import FarmerProfileService
        profile = FarmerProfile.all_objects.get(id=farmer_id)
        FarmerProfileService.update_sales_stats(profile)
        FarmerProfileService.recalculate_rating(profile)
        logger.info("Stats recalculated for farmer %s", farmer_id)
    except Exception as exc:
        logger.error("recalculate_farmer_stats failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_kyc_reminder(self):
    """
    Daily task: remind farmers who submitted KYC > 3 days ago and are still PENDING.
    """
    try:
        from datetime import timedelta
        from django.utils import timezone
        from .models import FarmerProfile, KYCStatus
        from apps.notifications.tasks import send_generic_notification

        cutoff = timezone.now() - timedelta(days=3)
        pending = FarmerProfile.all_objects.filter(
            kyc_status=KYCStatus.PENDING,
            kyc_submitted_at__lt=cutoff,
        ).select_related("user")

        for profile in pending:
            send_generic_notification.delay(
                user_id=str(profile.user.id),
                title="KYC Under Review",
                body="Your KYC documents are still under review. We'll notify you shortly.",
                channels=["push", "sms"],
            )
        logger.info("KYC reminders sent to %d farmers", pending.count())
    except Exception as exc:
        logger.error("send_kyc_reminder failed: %s", exc)
        raise self.retry(exc=exc)
