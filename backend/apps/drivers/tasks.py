"""
apps/drivers/tasks.py
Celery tasks for the drivers module.
"""
import logging
from celery import shared_task

logger = logging.getLogger("apps.drivers")


@shared_task(bind=True, max_retries=2, queue="notifications")
def notify_new_delivery_assigned(self, driver_user_id: str, delivery_id: str):
    """
    Notify a driver that a new delivery has been assigned to them.
    Dispatched by logistics/services.py after assign_driver().
    """
    try:
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import NotificationType
        from django.contrib.auth import get_user_model

        User = get_user_model()
        driver_user = User.objects.get(id=driver_user_id)

        NotificationDispatcher.dispatch(
            user=driver_user,
            notification_type=NotificationType.NEW_DELIVERY_ASSIGNED,
            title="New Delivery Assigned",
            body="A new delivery has been assigned to you. Tap to view details.",
            metadata={"delivery_id": delivery_id},
            channels=["IN_APP", "PUSH", "SMS"],
        )
    except Exception as exc:
        logger.error("notify_new_delivery_assigned failed: %s", exc)
        raise self.retry(exc=exc)
