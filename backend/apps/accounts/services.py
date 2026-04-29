"""
apps/accounts/services.py
All authentication business logic lives here.
Views call services. Services never call views.
"""

import hashlib
import secrets
from datetime import timedelta
from typing import Optional, Tuple

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import (
    BusinessRuleViolation,
    OTPError,
    PermissionDeniedError,
    ResourceNotFound,
)
from apps.core.utils import generate_otp, get_client_ip
from .models import OTP, OTPPurpose, PasswordResetToken, UserAddress

User = get_user_model()


# ─── Token Helpers ────────────────────────────────────────────────────────────

def generate_tokens_for_user(user) -> dict:
    """Generate JWT access + refresh tokens and return alongside user data."""
    from .serializers import UserSerializer
    refresh = RefreshToken.for_user(user)
    # Inject custom claims
    refresh["role"]        = user.role
    refresh["full_name"]   = user.full_name
    refresh["is_verified"] = user.is_verified
    return {
        "access":  str(refresh.access_token),
        "refresh": str(refresh),
        "user":    UserSerializer(user).data,
    }


# ─── Registration Service ─────────────────────────────────────────────────────

class RegistrationService:

    @staticmethod
    @transaction.atomic
    def register(
        first_name: str,
        last_name: str,
        email: str,
        phone: str,
        password: str,
        role: str,
    ) -> User:
        """
        Create a new user account.
        After creation, trigger OTP send for phone verification.
        Returns the created User (not yet verified).
        """
        user = User.objects.create_user(
            email=email,
            phone=phone,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            is_verified=False,
        )

        # Fire OTP for phone verification
        OTPService.create_and_send(user, OTPPurpose.PHONE_VERIFY, channel="sms")

        return user


# ─── OTP Service ─────────────────────────────────────────────────────────────

class OTPService:

    @staticmethod
    def create_and_send(user: User, purpose: str, channel: str = "sms") -> OTP:
        """
        Invalidate any prior OTPs for this purpose, generate a new one,
        persist it, and dispatch via the requested channel.
        """
        # Enforce resend cooldown (60 seconds)
        last_otp = (
            OTP.objects.filter(user=user, purpose=purpose, is_used=False)
            .order_by("-created_at")
            .first()
        )
        if last_otp:
            cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
            since_last = (timezone.now() - last_otp.created_at).total_seconds()
            if since_last < cooldown:
                remaining = int(cooldown - since_last)
                raise OTPError(
                    f"Please wait {remaining} seconds before requesting a new OTP.",
                    code="otp_cooldown",
                    status_code=429,
                )
            # Expire the old one
            OTP.objects.filter(user=user, purpose=purpose, is_used=False).update(is_used=True)

        code = generate_otp(6)
        otp  = OTP.objects.create(
            user=user,
            code=code,
            purpose=purpose,
            expires_at=timezone.now() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES),
        )

        # Dispatch (import here to avoid circular)
        from apps.notifications.tasks import send_otp_notification
        send_otp_notification.delay(
            user_id=str(user.id),
            otp_code=code,
            purpose=purpose,
            channel=channel,
        )

        return otp

    @staticmethod
    def verify(user: User, code: str, purpose: str) -> bool:
        """
        Validate OTP. Raises OTPError on any failure.
        Returns True on success and marks OTP as used.
        """
        otp = (
            OTP.objects.filter(user=user, purpose=purpose, is_used=False)
            .order_by("-created_at")
            .first()
        )

        if otp is None:
            raise OTPError("No active OTP found. Please request a new one.", code="otp_not_found", status_code=400)

        if otp.is_expired:
            raise OTPError("OTP has expired. Please request a new one.", code="otp_expired", status_code=400)

        if otp.attempt_count >= settings.OTP_MAX_ATTEMPTS:
            raise OTPError("Too many incorrect attempts. Please request a new OTP.", code="otp_locked", status_code=429)

        if otp.code != code:
            otp.increment_attempt()
            remaining = settings.OTP_MAX_ATTEMPTS - otp.attempt_count
            raise OTPError(
                f"Invalid OTP. {remaining} attempt(s) remaining.",
                code="otp_invalid",
                status_code=400,
            )

        otp.mark_used()
        return True


# ─── Login Service ────────────────────────────────────────────────────────────

class LoginService:

    @staticmethod
    def login_email_password(email: str, password: str, request=None) -> dict:
        """
        Standard email + password login.
        Returns token dict on success.
        """
        user = authenticate(request=request, username=email, password=password)
        if user is None:
            raise PermissionDeniedError("Invalid email or password.")
        if not user.is_active:
            raise PermissionDeniedError("This account has been deactivated.")

        # Update last login IP
        if request:
            user.last_login_ip = get_client_ip(request)
            user.save(update_fields=["last_login_ip"])

        return generate_tokens_for_user(user)

    @staticmethod
    def initiate_phone_login(phone: str) -> None:
        """
        Step 1 of phone OTP login: look up user by phone and send OTP.
        We never reveal whether the phone exists (security).
        """
        try:
            user = User.objects.get(phone=str(phone), is_active=True)
            OTPService.create_and_send(user, OTPPurpose.LOGIN, channel="sms")
        except User.DoesNotExist:
            # Silently ignore — do not leak phone existence
            pass

    @staticmethod
    def complete_phone_login(phone: str, code: str) -> dict:
        """Step 2: verify OTP and return tokens."""
        try:
            user = User.objects.get(phone=str(phone), is_active=True)
        except User.DoesNotExist:
            raise PermissionDeniedError("Invalid credentials.")

        OTPService.verify(user, code, OTPPurpose.LOGIN)
        return generate_tokens_for_user(user)

    @staticmethod
    def verify_phone(user: User, code: str) -> User:
        """Verify phone number after registration."""
        OTPService.verify(user, code, OTPPurpose.PHONE_VERIFY)
        user.is_verified = True
        user.save(update_fields=["is_verified"])
        return user


# ─── Password Service ─────────────────────────────────────────────────────────

class PasswordService:

    @staticmethod
    def change_password(user: User, current_password: str, new_password: str) -> None:
        if not user.check_password(current_password):
            raise PermissionDeniedError("Current password is incorrect.")
        user.set_password(new_password)
        user.save(update_fields=["password"])

    @staticmethod
    def initiate_reset(email: str) -> None:
        """Send password reset token. Silent if email not found."""
        try:
            user = User.objects.get(email__iexact=email, is_active=True)
        except User.DoesNotExist:
            return  # Silently return — never reveal email existence

        # Invalidate prior tokens
        PasswordResetToken.objects.filter(user=user, is_used=False).update(is_used=True)

        raw_token = secrets.token_urlsafe(48)
        hashed    = hashlib.sha256(raw_token.encode()).hexdigest()

        PasswordResetToken.objects.create(
            user=user,
            token=hashed,
            expires_at=timezone.now() + timedelta(hours=1),
        )

        from apps.notifications.tasks import send_password_reset_email
        send_password_reset_email.delay(
            user_id=str(user.id),
            raw_token=raw_token,
        )

    @staticmethod
    def complete_reset(raw_token: str, new_password: str) -> None:
        hashed = hashlib.sha256(raw_token.encode()).hexdigest()
        try:
            token_obj = PasswordResetToken.objects.select_related("user").get(token=hashed)
        except PasswordResetToken.DoesNotExist:
            raise BusinessRuleViolation("Invalid or expired reset link.")

        if not token_obj.is_valid:
            raise BusinessRuleViolation("This reset link has expired or already been used.")

        token_obj.user.set_password(new_password)
        token_obj.user.save(update_fields=["password"])
        token_obj.is_used = True
        token_obj.save(update_fields=["is_used"])


# ─── Social Auth Service ──────────────────────────────────────────────────────

class SocialAuthService:

    @staticmethod
    @transaction.atomic
    def authenticate_google(id_token: str, role: str = "CUSTOMER") -> dict:
        """
        Verify Google ID token, create or fetch user, return JWT tokens.
        """
        import google.auth.transport.requests
        from google.oauth2 import id_token as google_id_token

        try:
            request_obj = google.auth.transport.requests.Request()
            idinfo = google_id_token.verify_oauth2_token(
                id_token,
                request_obj,
                settings.GOOGLE_OAUTH2_CLIENT_ID,
            )
        except Exception:
            raise PermissionDeniedError("Invalid Google token. Please try again.")

        email      = idinfo.get("email")
        first_name = idinfo.get("given_name", "")
        last_name  = idinfo.get("family_name", "")

        if not email:
            raise BusinessRuleViolation("Google account did not provide an email address.")

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "first_name": first_name,
                "last_name":  last_name,
                "role":       role,
                "is_verified": True,
                # Phone is required — social users must link phone later
                "phone": f"+2630000000000",  # placeholder, must be updated
            },
        )

        return generate_tokens_for_user(user)


# ─── Address Service ──────────────────────────────────────────────────────────

class AddressService:

    @staticmethod
    def list_addresses(user: User):
        return UserAddress.objects.filter(user=user, is_active=True).order_by("-is_default", "-created_at")

    @staticmethod
    @transaction.atomic
    def create_address(user: User, data: dict) -> UserAddress:
        # If first address, make it default automatically
        if not UserAddress.objects.filter(user=user, is_active=True).exists():
            data["is_default"] = True
        return UserAddress.objects.create(user=user, **data)

    @staticmethod
    @transaction.atomic
    def set_default(user: User, address_id: str) -> UserAddress:
        try:
            address = UserAddress.objects.get(id=address_id, user=user, is_active=True)
        except UserAddress.DoesNotExist:
            raise ResourceNotFound("Address", str(address_id))
        address.is_default = True
        address.save()
        return address

    @staticmethod
    def delete_address(user: User, address_id: str) -> None:
        try:
            address = UserAddress.objects.get(id=address_id, user=user, is_active=True)
        except UserAddress.DoesNotExist:
            raise ResourceNotFound("Address", str(address_id))
        if address.is_default:
            raise BusinessRuleViolation("Cannot delete the default address. Set another address as default first.")
        address.soft_delete()
