"""
apps/notifications/tasks.py

All notification Celery tasks.
Every domain event dispatches to this module via .delay().
Tasks are routed to the 'notifications' queue.
"""

import logging
from celery import shared_task
from django.contrib.auth import get_user_model

from .models import NotificationChannel, NotificationType
from .providers import PushProvider, SMSProvider

logger = logging.getLogger("apps.notifications")
User   = get_user_model()


def _get_user(user_id: str):
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        logger.warning("Notification target user %s not found.", user_id)
        return None


# ─── OTP ──────────────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=10, queue="notifications")
def send_otp_notification(self, user_id: str, otp_code: str, purpose: str, channel: str = "sms"):
    try:
        from .dispatcher import NotificationDispatcher
        user = _get_user(user_id)
        if not user:
            return

        event_type = (
            NotificationType.OTP_LOGIN   if purpose == "LOGIN"        else
            NotificationType.OTP_VERIFY  if purpose == "PHONE_VERIFY" else
            NotificationType.OTP_VERIFY
        )
        NotificationDispatcher.dispatch(
            user=user,
            event_type=event_type,
            context={"code": otp_code, "user_name": user.first_name},
            channels=[NotificationChannel.SMS],
        )
    except Exception as exc:
        logger.error("send_otp_notification failed for user %s: %s", user_id, exc)
        raise self.retry(exc=exc)


# ─── Password Reset ───────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=10, queue="notifications")
def send_password_reset_email(self, user_id: str, raw_token: str):
    try:
        from .dispatcher import NotificationDispatcher
        from django.conf import settings

        user = _get_user(user_id)
        if not user:
            return

        reset_url = f"{settings.PAYNOW_RETURN_URL.rsplit('/', 2)[0]}/auth/reset-password?token={raw_token}"
        NotificationDispatcher.dispatch(
            user=user,
            event_type=NotificationType.PASSWORD_RESET,
            context={"user_name": user.first_name, "reset_url": reset_url},
            channels=[NotificationChannel.EMAIL],
        )
    except Exception as exc:
        logger.error("send_password_reset_email failed: %s", exc)
        raise self.retry(exc=exc)


# ─── Order Events ─────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_farmer_new_order(self, farmer_id: str, order_id: str, reference: str):
    try:
        from apps.farmers.models import FarmerProfile
        from .dispatcher import NotificationDispatcher

        farmer = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        NotificationDispatcher.dispatch(
            user=farmer.user,
            event_type=NotificationType.ORDER_PLACED,
            context={"reference": reference, "order_id": order_id},
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH, NotificationChannel.SMS],
            metadata={"order_id": order_id},
            deep_link=f"/dashboard/orders/{order_id}",
        )
    except Exception as exc:
        logger.error("notify_farmer_new_order failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_order_status_change(self, order_id: str, old_status: str, new_status: str):
    try:
        from apps.orders.models import Order
        from .dispatcher import NotificationDispatcher

        order = Order.objects.select_related(
            "customer", "farmer__user", "driver"
        ).get(id=order_id)

        event_map = {
            "ACCEPTED":   (NotificationType.ORDER_ACCEPTED,   [order.customer]),
            "PROCESSING": (NotificationType.ORDER_PROCESSING, [order.customer]),
            "READY":      (NotificationType.ORDER_READY,      [order.customer]),
            "DISPATCHED": (NotificationType.ORDER_DISPATCHED, [order.customer]),
            "DELIVERED":  (NotificationType.ORDER_DELIVERED,  [order.customer, order.farmer.user]),
            "CANCELLED":  (NotificationType.ORDER_CANCELLED,  [order.customer, order.farmer.user]),
            "REJECTED":   (NotificationType.ORDER_REJECTED,   [order.customer]),
        }

        entry = event_map.get(new_status)
        if not entry:
            return

        event_type, recipients = entry
        context = {
            "reference":   order.reference,
            "farmer_name": order.farmer.display_name,
            "amount":      str(order.total_amount),
            "reason":      order.cancellation_reason or "",
        }
        # Add driver name if dispatched
        if new_status == "DISPATCHED" and hasattr(order, "delivery") and order.delivery.driver:
            context["driver_name"] = order.delivery.driver.display_name

        channels = [NotificationChannel.IN_APP, NotificationChannel.PUSH, NotificationChannel.SMS]
        if new_status == "DISPATCHED":
            channels.append(NotificationChannel.WHATSAPP)

        for recipient in recipients:
            NotificationDispatcher.dispatch(
                user=recipient,
                event_type=event_type,
                context=context,
                channels=channels,
                metadata={"order_id": order_id},
                deep_link=f"/orders/{order_id}",
            )
    except Exception as exc:
        logger.error("notify_order_status_change failed for order %s: %s", order_id, exc)
        raise self.retry(exc=exc)


# ─── Payment Events ───────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_payment_confirmed(self, order_id: str, payment_id: str):
    try:
        from apps.orders.models import Order
        from .dispatcher import NotificationDispatcher

        order = Order.objects.select_related("customer").get(id=order_id)
        NotificationDispatcher.dispatch(
            user=order.customer,
            event_type=NotificationType.PAYMENT_CONFIRMED,
            context={
                "reference": order.reference,
                "amount":    str(order.total_amount),
            },
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH, NotificationChannel.SMS],
            metadata={"order_id": order_id, "payment_id": payment_id},
            deep_link=f"/orders/{order_id}",
        )
    except Exception as exc:
        logger.error("notify_payment_confirmed failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_payment_failed(self, order_id: str, reason: str = ""):
    try:
        from apps.orders.models import Order
        from .dispatcher import NotificationDispatcher

        order = Order.objects.select_related("customer").get(id=order_id)
        NotificationDispatcher.dispatch(
            user=order.customer,
            event_type=NotificationType.PAYMENT_FAILED,
            context={"reference": order.reference, "reason": reason},
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH],
            metadata={"order_id": order_id},
        )
    except Exception as exc:
        logger.error("notify_payment_failed failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_refund_initiated(self, order_id: str, amount: str):
    try:
        from apps.orders.models import Order
        from .dispatcher import NotificationDispatcher

        order = Order.objects.select_related("customer").get(id=order_id)
        NotificationDispatcher.dispatch(
            user=order.customer,
            event_type=NotificationType.REFUND_INITIATED,
            context={"reference": order.reference, "amount": amount},
            channels=[NotificationChannel.IN_APP, NotificationChannel.SMS],
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── KYC Events ───────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_admin_kyc_submission(self, farmer_id: str):
    """Notify all ADMIN users about a new KYC submission."""
    try:
        from apps.farmers.models import FarmerProfile
        from .dispatcher import NotificationDispatcher

        farmer    = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        admins    = User.objects.filter(role="ADMIN", is_active=True)
        for admin in admins:
            NotificationDispatcher.dispatch(
                user=admin,
                event_type=NotificationType.KYC_SUBMITTED,
                context={
                    "farmer_name": farmer.display_name,
                    "farmer_id":   str(farmer_id),
                },
                channels=[NotificationChannel.IN_APP, NotificationChannel.EMAIL],
                deep_link=f"/admin/kyc/{farmer_id}",
            )
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_farmer_kyc_result(self, farmer_id: str, status: str, reason: str = ""):
    try:
        from apps.farmers.models import FarmerProfile
        from .dispatcher import NotificationDispatcher

        farmer     = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        event_type = NotificationType.KYC_APPROVED if status == "APPROVED" else NotificationType.KYC_REJECTED
        NotificationDispatcher.dispatch(
            user=farmer.user,
            event_type=event_type,
            context={"reason": reason, "farmer_name": farmer.display_name},
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH, NotificationChannel.SMS],
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── Product Events ───────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, queue="notifications")
def notify_farmer_low_stock(self, farmer_id: str, product_id: str, product_name: str, remaining: int):
    try:
        from apps.farmers.models import FarmerProfile
        from apps.products.models import Product
        from .dispatcher import NotificationDispatcher

        farmer  = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        product = Product.all_objects.get(id=product_id)
        NotificationDispatcher.dispatch(
            user=farmer.user,
            event_type=NotificationType.LOW_STOCK,
            context={
                "product_name": product_name,
                "remaining":    str(remaining),
                "unit":         product.unit,
            },
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH],
            metadata={"product_id": product_id},
            deep_link=f"/dashboard/products/{product_id}",
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── Logistics Events ─────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_driver_new_delivery(self, driver_id: str, delivery_id: str, order_reference: str):
    try:
        from apps.drivers.models import DriverProfile
        from .dispatcher import NotificationDispatcher

        driver = DriverProfile.all_objects.select_related("user").get(id=driver_id)
        NotificationDispatcher.dispatch(
            user=driver.user,
            event_type=NotificationType.NEW_DELIVERY_ASSIGNED,
            context={"order_reference": order_reference, "delivery_id": delivery_id},
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH, NotificationChannel.SMS],
            metadata={"delivery_id": delivery_id},
            deep_link=f"/(tabs)/deliveries",
        )
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15, queue="notifications")
def notify_delivery_status_change(self, delivery_id: str, new_status: str):
    try:
        from apps.logistics.models import Delivery
        from .dispatcher import NotificationDispatcher

        delivery = Delivery.objects.select_related(
            "order__customer", "driver__user"
        ).get(id=delivery_id)

        event_map = {
            "DELIVERED": NotificationType.DELIVERY_DELIVERED,
            "FAILED":    NotificationType.DELIVERY_FAILED,
            "IN_TRANSIT": NotificationType.DELIVERY_IN_TRANSIT,
            "PICKED_UP":  NotificationType.DELIVERY_PICKED_UP,
        }
        event_type = event_map.get(new_status)
        if not event_type:
            return

        context = {
            "order_reference": delivery.order.reference,
            "driver_name":     delivery.driver.display_name if delivery.driver else "Driver",
        }
        NotificationDispatcher.dispatch(
            user=delivery.order.customer,
            event_type=event_type,
            context=context,
            channels=[NotificationChannel.IN_APP, NotificationChannel.PUSH],
            metadata={"delivery_id": delivery_id, "order_id": str(delivery.order_id)},
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── Payout Events ────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, queue="notifications")
def notify_farmer_payout_initiated(self, farmer_id: str, amount: str, reference: str):
    try:
        from apps.farmers.models import FarmerProfile
        from .dispatcher import NotificationDispatcher

        farmer = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        NotificationDispatcher.dispatch(
            user=farmer.user,
            event_type=NotificationType.PAYOUT_INITIATED,
            context={"amount": amount, "reference": reference},
            channels=[NotificationChannel.IN_APP, NotificationChannel.SMS],
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── Generic / Admin ──────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, queue="notifications")
def send_generic_notification(self, user_id: str, title: str, body: str, channels: list = None):
    try:
        from .dispatcher import NotificationDispatcher
        user = _get_user(user_id)
        if not user:
            return
        channel_list = channels or [NotificationChannel.IN_APP, NotificationChannel.PUSH]
        from .models import Notification
        Notification.objects.create(
            user=user,
            type=NotificationType.GENERIC,
            title=title,
            body=body,
        )
    except Exception as exc:
        raise self.retry(exc=exc)


# ─── Retry Failed Deliveries ──────────────────────────────────────────────────

@shared_task(bind=True, max_retries=2, queue="notifications")
def retry_failed_notifications(self):
    """
    Periodic task: retry FAILED notification deliveries (up to 3 retries).
    Runs every 10 minutes via Celery Beat.
    """
    try:
        from .models import NotificationDelivery

        failed = NotificationDelivery.objects.filter(
            status="FAILED",
            retry_count__lt=3,
        ).select_related("user", "notification")[:50]

        retried = 0
        for delivery in failed:
            try:
                if delivery.channel == NotificationChannel.PUSH:
                    result = PushProvider.send(
                        fcm_token=delivery.user.fcm_token or "",
                        title=delivery.notification.title if delivery.notification else "Proagromark",
                        body=delivery.notification.body  if delivery.notification else delivery.recipient,
                    )
                elif delivery.channel == NotificationChannel.SMS:
                    result = SMSProvider.send(
                        to_phone=delivery.recipient,
                        body=delivery.notification.body if delivery.notification else "",
                    )
                else:
                    continue

                delivery.status      = "SENT" if result.success else "FAILED"
                delivery.provider_id = result.provider_id
                delivery.error       = result.error
                delivery.retry_count += 1
                delivery.save(update_fields=["status", "provider_id", "error", "retry_count", "updated_at"])
                if result.success:
                    retried += 1

            except Exception as e:
                delivery.retry_count += 1
                delivery.save(update_fields=["retry_count"])

        logger.info("Retried %d failed notification deliveries.", retried)
    except Exception as exc:
        raise self.retry(exc=exc)
