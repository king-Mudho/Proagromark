"""
apps/accounts/tests/test_auth.py
Full test coverage: registration, OTP, login, password, profile, addresses.
"""

import pytest
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch, MagicMock
from rest_framework import status


# ─── Registration ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRegistration:

    def test_register_customer_success(self, api_client):
        url = reverse("auth-register")
        payload = {
            "first_name":       "Tendai",
            "last_name":        "Moyo",
            "email":            "tendai@example.com",
            "phone":            "+263771234567",
            "password":         "SecurePass1!",
            "confirm_password": "SecurePass1!",
            "role":             "CUSTOMER",
        }
        with patch("apps.notifications.tasks.send_otp_notification.delay"):
            resp = api_client.post(url, payload, format="json")

        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["success"] is True
        assert resp.data["data"]["email"] == "tendai@example.com"
        assert resp.data["data"]["role"] == "CUSTOMER"
        assert resp.data["data"]["is_verified"] is False

    def test_register_farmer_success(self, api_client):
        url = reverse("auth-register")
        payload = {
            "first_name":       "Chipo",
            "last_name":        "Dube",
            "email":            "chipo@farm.com",
            "phone":            "+263772345678",
            "password":         "FarmPass1!",
            "confirm_password": "FarmPass1!",
            "role":             "FARMER",
        }
        with patch("apps.notifications.tasks.send_otp_notification.delay"):
            resp = api_client.post(url, payload, format="json")

        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["role"] == "FARMER"

    def test_register_duplicate_email(self, api_client, customer_user):
        url = reverse("auth-register")
        payload = {
            "first_name": "Other", "last_name": "User",
            "email": customer_user.email,
            "phone": "+263773456789",
            "password": "NewPass1!", "confirm_password": "NewPass1!",
            "role": "CUSTOMER",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_password_mismatch(self, api_client):
        url = reverse("auth-register")
        payload = {
            "first_name": "A", "last_name": "B",
            "email": "new@test.com", "phone": "+263774567890",
            "password": "Pass1!", "confirm_password": "Different1!",
            "role": "CUSTOMER",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_invalid_phone(self, api_client):
        url = reverse("auth-register")
        payload = {
            "first_name": "A", "last_name": "B",
            "email": "valid@test.com", "phone": "+44712345678",
            "password": "Pass1Word!", "confirm_password": "Pass1Word!",
            "role": "CUSTOMER",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── OTP ──────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestOTP:

    def test_request_otp_for_existing_phone(self, api_client, customer_user):
        url = reverse("auth-otp-request")
        with patch("apps.notifications.tasks.send_otp_notification.delay") as mock_send:
            resp = api_client.post(url, {
                "phone": str(customer_user.phone),
                "purpose": "LOGIN",
            }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        mock_send.assert_called_once()

    def test_request_otp_for_nonexistent_phone_is_silent(self, api_client):
        url = reverse("auth-otp-request")
        with patch("apps.notifications.tasks.send_otp_notification.delay") as mock_send:
            resp = api_client.post(url, {
                "phone": "+263779999999",
                "purpose": "LOGIN",
            }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        mock_send.assert_not_called()

    def test_verify_phone_success(self, api_client, customer_user):
        from apps.accounts.models import OTP, OTPPurpose
        # Create a valid OTP
        otp = OTP.objects.create(
            user=customer_user,
            code="123456",
            purpose=OTPPurpose.PHONE_VERIFY,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        api_client.force_authenticate(user=customer_user)
        url = reverse("auth-otp-verify-phone")
        resp = api_client.post(url, {
            "phone": str(customer_user.phone),
            "code": "123456",
            "purpose": "PHONE_VERIFY",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        customer_user.refresh_from_db()
        assert customer_user.is_verified is True

    def test_verify_phone_wrong_code(self, api_client, customer_user):
        from apps.accounts.models import OTP, OTPPurpose
        OTP.objects.create(
            user=customer_user,
            code="123456",
            purpose=OTPPurpose.PHONE_VERIFY,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        api_client.force_authenticate(user=customer_user)
        url = reverse("auth-otp-verify-phone")
        resp = api_client.post(url, {
            "phone": str(customer_user.phone),
            "code": "000000",
            "purpose": "PHONE_VERIFY",
        }, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_verify_phone_expired_otp(self, api_client, customer_user):
        from apps.accounts.models import OTP, OTPPurpose
        OTP.objects.create(
            user=customer_user,
            code="123456",
            purpose=OTPPurpose.PHONE_VERIFY,
            expires_at=timezone.now() - timedelta(minutes=1),  # already expired
        )
        api_client.force_authenticate(user=customer_user)
        url = reverse("auth-otp-verify-phone")
        resp = api_client.post(url, {
            "phone": str(customer_user.phone),
            "code": "123456",
            "purpose": "PHONE_VERIFY",
        }, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ─── Login ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestLogin:

    def test_email_password_login_success(self, api_client, customer_user):
        url = reverse("auth-login")
        resp = api_client.post(url, {
            "email": customer_user.email,
            "password": "TestPass123!",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert "access" in resp.data["data"]
        assert "refresh" in resp.data["data"]
        assert resp.data["data"]["user"]["id"] == str(customer_user.id)

    def test_email_password_login_wrong_password(self, api_client, customer_user):
        url = reverse("auth-login")
        resp = api_client.post(url, {
            "email": customer_user.email,
            "password": "WrongPassword!",
        }, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_phone_login_flow(self, api_client, customer_user):
        from apps.accounts.models import OTP, OTPPurpose
        # Step 1 — initiate
        with patch("apps.notifications.tasks.send_otp_notification.delay"):
            resp1 = api_client.post(reverse("auth-phone-login-initiate"), {
                "phone": str(customer_user.phone),
            }, format="json")
        assert resp1.status_code == status.HTTP_200_OK

        # Step 2 — complete
        otp = OTP.objects.filter(user=customer_user, purpose=OTPPurpose.LOGIN).latest("created_at")
        resp2 = api_client.post(reverse("auth-phone-login-complete"), {
            "phone": str(customer_user.phone),
            "code": otp.code,
            "purpose": "LOGIN",
        }, format="json")
        assert resp2.status_code == status.HTTP_200_OK
        assert "access" in resp2.data["data"]


# ─── Profile ──────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestProfile:

    def test_get_me(self, customer_client, customer_user):
        resp = customer_client.get(reverse("auth-me"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["id"] == str(customer_user.id)

    def test_update_profile(self, customer_client, customer_user):
        resp = customer_client.patch(reverse("auth-me"), {
            "first_name": "Updated",
            "last_name":  "Name",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        customer_user.refresh_from_db()
        assert customer_user.first_name == "Updated"

    def test_me_unauthenticated(self, api_client):
        resp = api_client.get(reverse("auth-me"))
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ─── Password ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPassword:

    def test_change_password_success(self, customer_client, customer_user):
        resp = customer_client.post(reverse("auth-password-change"), {
            "current_password": "TestPass123!",
            "new_password":     "NewSecure1!",
            "confirm_password": "NewSecure1!",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        customer_user.refresh_from_db()
        assert customer_user.check_password("NewSecure1!")

    def test_change_password_wrong_current(self, customer_client):
        resp = customer_client.post(reverse("auth-password-change"), {
            "current_password": "WrongPass1!",
            "new_password":     "NewPass1!",
            "confirm_password": "NewPass1!",
        }, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_forgot_password_sends_email(self, api_client, customer_user):
        with patch("apps.notifications.tasks.send_password_reset_email.delay") as mock:
            resp = api_client.post(reverse("auth-password-forgot"), {
                "email": customer_user.email,
            }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        mock.assert_called_once()

    def test_forgot_password_unknown_email_is_silent(self, api_client):
        with patch("apps.notifications.tasks.send_password_reset_email.delay") as mock:
            resp = api_client.post(reverse("auth-password-forgot"), {
                "email": "nobody@example.com",
            }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        mock.assert_not_called()


# ─── Addresses ────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAddresses:

    def test_create_address(self, customer_client):
        resp = customer_client.post(reverse("auth-addresses"), {
            "label":    "Home",
            "line1":    "15 Samora Machel Ave",
            "city":     "Harare",
            "province": "Harare",
            "country":  "Zimbabwe",
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["is_default"] is True  # first address auto-default

    def test_list_addresses(self, customer_client):
        # Create one first
        customer_client.post(reverse("auth-addresses"), {
            "label": "Work", "line1": "5 Jason Moyo", "city": "Harare",
            "province": "Harare", "country": "Zimbabwe",
        }, format="json")
        resp = customer_client.get(reverse("auth-addresses"))
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data["data"]) >= 1

    def test_cannot_delete_default_address(self, customer_client):
        resp = customer_client.post(reverse("auth-addresses"), {
            "label": "Home", "line1": "5 Jason Moyo",
            "city": "Harare", "province": "Harare", "country": "Zimbabwe",
        }, format="json")
        addr_id = resp.data["data"]["id"]
        del_resp = customer_client.delete(f"/api/v1/auth/addresses/{addr_id}/")
        assert del_resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
