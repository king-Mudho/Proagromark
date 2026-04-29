"""
apps/notifications/dispatcher.py

Central notification dispatcher.
Handles:
  - Creating in-app Notification records
  - Routing to SMS / WhatsApp / Push / Email providers
  - Logging every delivery attempt
  - Template rendering with context variables
"""

import logging
from typing import Optional
from django.contrib.auth import get_user_model
from django.db import transaction

from .models import (
    Notification, NotificationDelivery, NotificationTemplate,
    NotificationType, NotificationChannel,
)
from .providers import SMSProvider, WhatsAppProvider, PushProvider, EmailProvider

logger = logging.getLogger("apps.notifications")
User   = get_user_model()


# ─── Default templates (used if DB template not found) ────────────────────────

DEFAULT_TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    NotificationType.ORDER_PLACED: {
        NotificationChannel.IN_APP: {
            "title": "Order Placed 🛒",
            "body":  "Your order {{reference}} has been placed. Waiting for farmer confirmation.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Your order {{reference}} has been placed! Total: ${{amount}}. We'll notify you when it's confirmed.",
        },
        NotificationChannel.PUSH: {
            "title": "Order Placed! 🛒",
            "body":  "Order {{reference}} placed. Total: ${{amount}}.",
        },
    },
    NotificationType.ORDER_ACCEPTED: {
        NotificationChannel.IN_APP: {
            "title": "Order Accepted ✅",
            "body":  "{{farmer_name}} has accepted your order {{reference}} and will start preparing it.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Good news! {{farmer_name}} accepted your order {{reference}}. Preparing now.",
        },
        NotificationChannel.PUSH: {
            "title": "Order Accepted ✅",
            "body":  "{{farmer_name}} accepted your order. Preparing now!",
        },
    },
    NotificationType.ORDER_DISPATCHED: {
        NotificationChannel.IN_APP: {
            "title": "Order On Its Way! 🚚",
            "body":  "Your order {{reference}} has been picked up by the driver and is on its way to you.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Your order {{reference}} is on its way! Driver: {{driver_name}}.",
        },
        NotificationChannel.PUSH: {
            "title": "On the Way! 🚚",
            "body":  "Your order is being delivered. Driver: {{driver_name}}.",
        },
        NotificationChannel.WHATSAPP: {
            "title": "",
            "body":  "🚚 *Proagromark Update*\nYour order *{{reference}}* is on its way!\nDriver: {{driver_name}}\nTrack: {{tracking_url}}",
        },
    },
    NotificationType.ORDER_DELIVERED: {
        NotificationChannel.IN_APP: {
            "title": "Order Delivered! 🎉",
            "body":  "Your order {{reference}} has been delivered. Enjoy your fresh produce!",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Order {{reference}} delivered! Please rate your experience. Thank you!",
        },
        NotificationChannel.PUSH: {
            "title": "Delivered! 🎉",
            "body":  "Order {{reference}} delivered. Tap to rate your experience.",
        },
    },
    NotificationType.ORDER_CANCELLED: {
        NotificationChannel.IN_APP: {
            "title": "Order Cancelled",
            "body":  "Order {{reference}} has been cancelled. {{reason}}",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Your order {{reference}} was cancelled. {{reason}} A refund will be processed if payment was made.",
        },
        NotificationChannel.PUSH: {
            "title": "Order Cancelled",
            "body":  "Order {{reference}} was cancelled.",
        },
    },
    NotificationType.PAYMENT_CONFIRMED: {
        NotificationChannel.IN_APP: {
            "title": "Payment Confirmed 💳",
            "body":  "Payment of ${{amount}} for order {{reference}} confirmed.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Payment of ${{amount}} for order {{reference}} confirmed. Thank you!",
        },
        NotificationChannel.PUSH: {
            "title": "Payment Confirmed 💳",
            "body":  "${{amount}} payment confirmed for order {{reference}}.",
        },
    },
    NotificationType.PAYMENT_FAILED: {
        NotificationChannel.IN_APP: {
            "title": "Payment Failed ❌",
            "body":  "Your payment for order {{reference}} failed. Please retry.",
        },
        NotificationChannel.PUSH: {
            "title": "Payment Failed ❌",
            "body":  "Payment failed for order {{reference}}. Tap to retry.",
        },
    },
    NotificationType.KYC_APPROVED: {
        NotificationChannel.IN_APP: {
            "title": "KYC Approved ✅",
            "body":  "Your identity has been verified! You can now list products on Proagromark.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Congratulations! Your KYC has been approved. Start listing your products now.",
        },
        NotificationChannel.PUSH: {
            "title": "KYC Approved! ✅",
            "body":  "Identity verified. Start listing your products now.",
        },
    },
    NotificationType.KYC_REJECTED: {
        NotificationChannel.IN_APP: {
            "title": "KYC Rejected ❌",
            "body":  "Your KYC submission was rejected. Reason: {{reason}}. Please resubmit.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: Your KYC was rejected. Reason: {{reason}}. Please resubmit with valid documents.",
        },
        NotificationChannel.PUSH: {
            "title": "KYC Rejected",
            "body":  "Reason: {{reason}}. Please resubmit.",
        },
    },
    NotificationType.LOW_STOCK: {
        NotificationChannel.IN_APP: {
            "title": "Low Stock Alert ⚠️",
            "body":  "{{product_name}} is running low — only {{remaining}} {{unit}} left.",
        },
        NotificationChannel.PUSH: {
            "title": "Low Stock ⚠️",
            "body":  "{{product_name}}: only {{remaining}} {{unit}} remaining.",
        },
    },
    NotificationType.NEW_DELIVERY_ASSIGNED: {
        NotificationChannel.IN_APP: {
            "title": "New Delivery! 🚚",
            "body":  "You've been assigned order {{order_reference}}. Check your deliveries.",
        },
        NotificationChannel.PUSH: {
            "title": "New Delivery! 🚚",
            "body":  "Order {{order_reference}} assigned to you. Tap to view details.",
        },
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Proagromark: New delivery assigned — Order {{order_reference}}. Open the app to accept.",
        },
    },
    NotificationType.OTP_LOGIN: {
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Your Proagromark login code is {{code}}. Valid for 10 minutes. Do not share.",
        },
    },
    NotificationType.OTP_VERIFY: {
        NotificationChannel.SMS: {
            "title": "",
            "body":  "Your Proagromark verification code is {{code}}. Valid for 10 minutes.",
        },
    },
    NotificationType.PASSWORD_RESET: {
        NotificationChannel.EMAIL: {
            "title": "Reset Your Proagromark Password",
            "body":  "Click the link below to reset your password:\n\n{{reset_url}}\n\nThis link expires in 1 hour.",
        },
    },
}


# ─── Template resolver ────────────────────────────────────────────────────────

def _get_template(event_type: str, channel: str) -> Optional[dict]:
    """Try DB template first, fall back to DEFAULT_TEMPLATES."""
    try:
        tmpl = NotificationTemplate.objects.get(
            event_type=event_type, channel=channel, is_active=True
        )
        return {"title": tmpl.title, "body": tmpl.body, "_db": tmpl}
    except NotificationTemplate.DoesNotExist:
        pass

    defaults = DEFAULT_TEMPLATES.get(event_type, {})
    return defaults.get(channel)


def _render(template: dict, context: dict) -> tuple[str, str]:
    title = template.get("title", "")
    body  = template.get("body", "")
    for key, value in context.items():
        placeholder = f"{{{{{key}}}}}"
        title = title.replace(placeholder, str(value))
        body  = body.replace(placeholder, str(value))
    return title, body


# ─── Core Dispatcher ──────────────────────────────────────────────────────────

class NotificationDispatcher:

    @staticmethod
    @transaction.atomic
    def dispatch(
        user,
        event_type: str,
        context: dict,
        channels: list[str] = None,
        metadata: dict = None,
        deep_link: str = "",
    ) -> Notification | None:
        """
        Central dispatch method. Creates in-app notification and sends via requested channels.

        Args:
            user:       User instance
            event_type: NotificationType value
            context:    Dict of template variables (e.g. {reference, amount, ...})
            channels:   List of NotificationChannel values. Defaults to [IN_APP, PUSH, SMS].
            metadata:   Extra data stored on the notification (for deep linking)
            deep_link:  URL/route for tapping the notification
        """
        if channels is None:
            channels = [
                NotificationChannel.IN_APP,
                NotificationChannel.PUSH,
                NotificationChannel.SMS,
            ]

        notification = None

        # ── In-App ────────────────────────────────────────────────────────────
        if NotificationChannel.IN_APP in channels:
            tmpl = _get_template(event_type, NotificationChannel.IN_APP)
            if tmpl:
                title, body = _render(tmpl, context)
                notification = Notification.objects.create(
                    user=user,
                    type=event_type,
                    title=title,
                    body=body,
                    metadata=metadata or context,
                    deep_link=deep_link,
                )

        # ── Push ──────────────────────────────────────────────────────────────
        if NotificationChannel.PUSH in channels:
            tmpl = _get_template(event_type, NotificationChannel.PUSH)
            if tmpl:
                title, body = _render(tmpl, context)
                fcm_token   = getattr(user, "fcm_token", "")
                delivery    = NotificationDelivery.objects.create(
                    notification=notification,
                    user=user,
                    channel=NotificationChannel.PUSH,
                    recipient=fcm_token[:50] + "…" if len(fcm_token) > 50 else fcm_token,
                )
                result = PushProvider.send(
                    fcm_token=fcm_token,
                    title=title,
                    body=body,
                    data=metadata or {},
                )
                delivery.status     = "SENT" if result.success else "FAILED"
                delivery.provider_id = result.provider_id
                delivery.error       = result.error
                delivery.save(update_fields=["status", "provider_id", "error", "updated_at"])

        # ── SMS ───────────────────────────────────────────────────────────────
        if NotificationChannel.SMS in channels:
            tmpl = _get_template(event_type, NotificationChannel.SMS)
            phone = str(getattr(user, "phone", "") or "")
            if tmpl and phone:
                _, body = _render(tmpl, context)
                delivery = NotificationDelivery.objects.create(
                    notification=notification,
                    user=user,
                    channel=NotificationChannel.SMS,
                    recipient=phone,
                )
                result = SMSProvider.send(to_phone=phone, body=body)
                delivery.status     = "SENT" if result.success else "FAILED"
                delivery.provider_id = result.provider_id
                delivery.error       = result.error
                delivery.save(update_fields=["status", "provider_id", "error", "updated_at"])

        # ── WhatsApp ──────────────────────────────────────────────────────────
        if NotificationChannel.WHATSAPP in channels:
            tmpl = _get_template(event_type, NotificationChannel.WHATSAPP)
            phone = str(getattr(user, "phone", "") or "")
            if tmpl and phone:
                _, body = _render(tmpl, context)
                delivery = NotificationDelivery.objects.create(
                    notification=notification,
                    user=user,
                    channel=NotificationChannel.WHATSAPP,
                    recipient=phone,
                )
                result = WhatsAppProvider.send(to_phone=phone, body=body)
                delivery.status     = "SENT" if result.success else "FAILED"
                delivery.provider_id = result.provider_id
                delivery.error       = result.error
                delivery.save(update_fields=["status", "provider_id", "error", "updated_at"])

        # ── Email ─────────────────────────────────────────────────────────────
        if NotificationChannel.EMAIL in channels:
            tmpl = _get_template(event_type, NotificationChannel.EMAIL)
            if tmpl and user.email:
                subject, body = _render(tmpl, context)
                delivery = NotificationDelivery.objects.create(
                    notification=notification,
                    user=user,
                    channel=NotificationChannel.EMAIL,
                    recipient=user.email,
                )
                result = EmailProvider.send(to_email=user.email, subject=subject, body=body)
                delivery.status     = "SENT" if result.success else "FAILED"
                delivery.provider_id = result.provider_id
                delivery.error       = result.error
                delivery.save(update_fields=["status", "provider_id", "error", "updated_at"])

        return notification
