"""
apps/notifications/providers.py

Channel-specific send implementations:
  - SMSProvider       — Twilio SMS
  - WhatsAppProvider  — Twilio WhatsApp
  - PushProvider      — Firebase Cloud Messaging
  - EmailProvider     — Django email backend
"""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("apps.notifications")


@dataclass
class SendResult:
    success:     bool
    provider_id: str = ""
    error:       str = ""


# ─── SMS (Twilio) ─────────────────────────────────────────────────────────────

class SMSProvider:

    @staticmethod
    def send(to_phone: str, body: str) -> SendResult:
        try:
            from twilio.rest import Client
            from django.conf import settings

            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            message = client.messages.create(
                body=body,
                from_=settings.TWILIO_FROM_NUMBER,
                to=to_phone,
            )
            logger.info("SMS sent to %s — SID: %s", to_phone, message.sid)
            return SendResult(success=True, provider_id=message.sid)

        except Exception as e:
            logger.error("SMS send failed to %s: %s", to_phone, e)
            return SendResult(success=False, error=str(e))


# ─── WhatsApp (Twilio) ────────────────────────────────────────────────────────

class WhatsAppProvider:

    @staticmethod
    def send(to_phone: str, body: str) -> SendResult:
        try:
            from twilio.rest import Client
            from django.conf import settings

            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            # Twilio WhatsApp requires "whatsapp:" prefix
            from_wa = settings.TWILIO_WHATSAPP_FROM
            to_wa   = f"whatsapp:{to_phone}" if not to_phone.startswith("whatsapp:") else to_phone

            message = client.messages.create(
                body=body,
                from_=from_wa,
                to=to_wa,
            )
            logger.info("WhatsApp sent to %s — SID: %s", to_phone, message.sid)
            return SendResult(success=True, provider_id=message.sid)

        except Exception as e:
            logger.error("WhatsApp send failed to %s: %s", to_phone, e)
            return SendResult(success=False, error=str(e))


# ─── Push (Firebase Cloud Messaging) ─────────────────────────────────────────

class PushProvider:

    _app_initialized = False

    @classmethod
    def _ensure_app(cls):
        if cls._app_initialized:
            return
        try:
            import firebase_admin
            from firebase_admin import credentials
            from django.conf import settings

            if not firebase_admin._apps:
                cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
                firebase_admin.initialize_app(cred)
            cls._app_initialized = True
        except Exception as e:
            logger.error("Firebase initialization failed: %s", e)
            raise

    @classmethod
    def send(cls, fcm_token: str, title: str, body: str, data: dict = None) -> SendResult:
        if not fcm_token:
            return SendResult(success=False, error="No FCM token for user.")

        try:
            cls._ensure_app()
            from firebase_admin import messaging

            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data={k: str(v) for k, v in (data or {}).items()},
                token=fcm_token,
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        icon="ic_notification",
                        color="#16a34a",
                        sound="default",
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            alert=messaging.ApsAlert(title=title, body=body),
                            badge=1,
                            sound="default",
                        )
                    )
                ),
            )
            response = messaging.send(message)
            logger.info("Push sent to FCM token %s…: %s", fcm_token[:20], response)
            return SendResult(success=True, provider_id=response)

        except Exception as e:
            logger.error("Push send failed: %s", e)
            return SendResult(success=False, error=str(e))

    @classmethod
    def send_multicast(cls, fcm_tokens: list[str], title: str, body: str, data: dict = None) -> int:
        """Send to multiple devices. Returns count of successes."""
        if not fcm_tokens:
            return 0
        try:
            cls._ensure_app()
            from firebase_admin import messaging

            message = messaging.MulticastMessage(
                notification=messaging.Notification(title=title, body=body),
                data={k: str(v) for k, v in (data or {}).items()},
                tokens=fcm_tokens,
            )
            batch_response = messaging.send_each_for_multicast(message)
            success_count  = batch_response.success_count
            logger.info("Multicast push: %d/%d delivered.", success_count, len(fcm_tokens))
            return success_count
        except Exception as e:
            logger.error("Multicast push failed: %s", e)
            return 0


# ─── Email ────────────────────────────────────────────────────────────────────

class EmailProvider:

    @staticmethod
    def send(to_email: str, subject: str, body: str, html_body: str = "") -> SendResult:
        try:
            from django.core.mail import send_mail
            from django.conf import settings

            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[to_email],
                html_message=html_body or None,
                fail_silently=False,
            )
            logger.info("Email sent to %s — subject: %s", to_email, subject)
            return SendResult(success=True, provider_id=to_email)

        except Exception as e:
            logger.error("Email send failed to %s: %s", to_email, e)
            return SendResult(success=False, error=str(e))
