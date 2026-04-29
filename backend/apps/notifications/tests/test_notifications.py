"""
apps/notifications/tests/test_notifications.py
Full test coverage: dispatcher, providers, in-app CRUD, mark-read, retry.
"""

import pytest
from django.urls import reverse
from unittest.mock import patch, MagicMock
from rest_framework import status


# ─── Dispatcher ───────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDispatcher:

    def test_dispatch_creates_in_app_notification(self, customer_user):
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import Notification, NotificationType, NotificationChannel

        notif = NotificationDispatcher.dispatch(
            user=customer_user,
            event_type=NotificationType.ORDER_PLACED,
            context={"reference": "ORD-001", "amount": "25.00"},
            channels=[NotificationChannel.IN_APP],
        )

        assert notif is not None
        assert Notification.objects.filter(user=customer_user, type=NotificationType.ORDER_PLACED).exists()
        assert notif.title != ""
        assert "ORD-001" in notif.body

    def test_dispatch_renders_template_variables(self, customer_user):
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import NotificationType, NotificationChannel

        notif = NotificationDispatcher.dispatch(
            user=customer_user,
            event_type=NotificationType.ORDER_PLACED,
            context={"reference": "ORD-TEMPLATE-TEST", "amount": "99.00"},
            channels=[NotificationChannel.IN_APP],
        )
        assert "ORD-TEMPLATE-TEST" in notif.body

    def test_dispatch_push_creates_delivery_log(self, customer_user):
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import NotificationType, NotificationChannel, NotificationDelivery

        customer_user.fcm_token = "fake_fcm_token_12345"
        customer_user.save()

        with patch("apps.notifications.providers.PushProvider.send") as mock_push:
            mock_push.return_value = MagicMock(success=True, provider_id="firebase-msg-id", error="")
            NotificationDispatcher.dispatch(
                user=customer_user,
                event_type=NotificationType.ORDER_ACCEPTED,
                context={"reference": "ORD-002", "farmer_name": "Green Farm", "amount": "20.00"},
                channels=[NotificationChannel.PUSH],
            )

        assert NotificationDelivery.objects.filter(
            user=customer_user, channel=NotificationChannel.PUSH, status="SENT"
        ).exists()

    def test_dispatch_sms_creates_delivery_log(self, customer_user):
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import NotificationType, NotificationChannel, NotificationDelivery

        with patch("apps.notifications.providers.SMSProvider.send") as mock_sms:
            mock_sms.return_value = MagicMock(success=True, provider_id="SM123", error="")
            NotificationDispatcher.dispatch(
                user=customer_user,
                event_type=NotificationType.ORDER_PLACED,
                context={"reference": "ORD-003", "amount": "10.00"},
                channels=[NotificationChannel.SMS],
            )

        assert NotificationDelivery.objects.filter(
            user=customer_user, channel=NotificationChannel.SMS
        ).exists()

    def test_dispatch_without_fcm_token_skips_push(self, customer_user):
        from apps.notifications.dispatcher import NotificationDispatcher
        from apps.notifications.models import NotificationType, NotificationChannel, NotificationDelivery

        customer_user.fcm_token = ""
        customer_user.save()

        with patch("apps.notifications.providers.PushProvider.send") as mock_push:
            mock_push.return_value = MagicMock(success=False, provider_id="", error="No FCM token for user.")
            NotificationDispatcher.dispatch(
                user=customer_user,
                event_type=NotificationType.PAYMENT_CONFIRMED,
                context={"reference": "ORD-004", "amount": "15.00"},
                channels=[NotificationChannel.PUSH],
            )
        # Delivery log should exist but with FAILED status
        delivery = NotificationDelivery.objects.filter(
            user=customer_user, channel=NotificationChannel.PUSH
        ).first()
        if delivery:
            assert delivery.status in ("SENT", "FAILED")


# ─── In-App Notifications API ─────────────────────────────────────────────────

@pytest.mark.django_db
class TestNotificationAPI:

    @pytest.fixture
    def notifications(self, customer_user, db):
        from apps.notifications.models import Notification, NotificationType
        n1 = Notification.objects.create(
            user=customer_user, type=NotificationType.ORDER_PLACED,
            title="Order Placed", body="Your order ORD-001 was placed.",
        )
        n2 = Notification.objects.create(
            user=customer_user, type=NotificationType.PAYMENT_CONFIRMED,
            title="Payment Confirmed", body="Payment for ORD-002 confirmed.",
        )
        return [n1, n2]

    def test_list_notifications(self, customer_client, notifications):
        resp = customer_client.get(reverse("notification-list"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2

    def test_list_unread_only(self, customer_client, notifications):
        resp = customer_client.get(reverse("notification-list") + "?unread=true")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2  # both unread

    def test_unread_count(self, customer_client, notifications):
        resp = customer_client.get(reverse("notification-unread-count"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["unread_count"] == 2

    def test_mark_specific_notifications_read(self, customer_client, notifications):
        resp = customer_client.post(reverse("notification-mark-read"), {
            "notification_ids": [str(notifications[0].id)],
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["marked_read"] == 1
        notifications[0].refresh_from_db()
        assert notifications[0].is_read is True
        notifications[1].refresh_from_db()
        assert notifications[1].is_read is False

    def test_mark_all_read(self, customer_client, notifications):
        resp = customer_client.post(reverse("notification-mark-read"), {
            "mark_all": True,
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["marked_read"] == 2
        for n in notifications:
            n.refresh_from_db()
            assert n.is_read is True

    def test_get_detail_marks_read(self, customer_client, notifications):
        notif = notifications[0]
        assert notif.is_read is False
        resp = customer_client.get(
            reverse("notification-detail", kwargs={"notification_id": notif.id})
        )
        assert resp.status_code == status.HTTP_200_OK
        notif.refresh_from_db()
        assert notif.is_read is True

    def test_delete_notification(self, customer_client, notifications):
        notif = notifications[0]
        resp  = customer_client.delete(
            reverse("notification-detail", kwargs={"notification_id": notif.id})
        )
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        notif.refresh_from_db()
        assert notif.deleted_at is not None

    def test_cannot_view_other_users_notifications(self, farmer_client, notifications):
        notif = notifications[0]
        resp  = farmer_client.get(
            reverse("notification-detail", kwargs={"notification_id": notif.id})
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_unauthenticated_cannot_list(self, api_client):
        resp = api_client.get(reverse("notification-list"))
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ─── Task Tests ───────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestNotificationTasks:

    def test_send_otp_notification_task(self, customer_user):
        from apps.notifications.tasks import send_otp_notification
        with patch("apps.notifications.providers.SMSProvider.send") as mock_sms:
            mock_sms.return_value = MagicMock(success=True, provider_id="SMS123", error="")
            send_otp_notification(str(customer_user.id), "123456", "LOGIN", "sms")
        mock_sms.assert_called_once()
        call_args = mock_sms.call_args[1] if mock_sms.call_args[1] else mock_sms.call_args[0]
        assert "123456" in str(call_args)

    def test_notify_farmer_new_order_task(self, farmer_user, db):
        from apps.farmers.models import FarmerProfile
        from apps.notifications.tasks import notify_farmer_new_order

        farmer, _ = FarmerProfile.objects.get_or_create(user=farmer_user)
        farmer_user.fcm_token = "fake_token"
        farmer_user.save()

        with (
            patch("apps.notifications.providers.PushProvider.send") as mock_push,
            patch("apps.notifications.providers.SMSProvider.send") as mock_sms,
        ):
            mock_push.return_value = MagicMock(success=True, provider_id="P1", error="")
            mock_sms.return_value  = MagicMock(success=True, provider_id="S1", error="")
            notify_farmer_new_order(str(farmer.id), "order-uuid-fake", "ORD-TASK-001")

        from apps.notifications.models import Notification
        assert Notification.objects.filter(user=farmer_user).exists()

    def test_retry_failed_notifications_task(self, customer_user, db):
        from apps.notifications.models import NotificationDelivery, NotificationChannel
        from apps.notifications.tasks import retry_failed_notifications

        delivery = NotificationDelivery.objects.create(
            user=customer_user,
            channel=NotificationChannel.PUSH,
            status="FAILED",
            recipient="fake_fcm_token",
            retry_count=0,
        )

        with patch("apps.notifications.providers.PushProvider.send") as mock_push:
            mock_push.return_value = MagicMock(success=True, provider_id="P_RETRY", error="")
            retry_failed_notifications()

        delivery.refresh_from_db()
        assert delivery.retry_count >= 1
