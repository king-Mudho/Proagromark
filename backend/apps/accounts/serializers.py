"""
apps/accounts/serializers.py
All authentication and user-profile serializers.
Frontend contracts are strict — field names match exactly what the API returns.
"""

import re
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from phonenumber_field.serializerfields import PhoneNumberField

from .models import OTP, OTPPurpose, UserAddress

User = get_user_model()

# ─── Helpers ──────────────────────────────────────────────────────────────────

ZIMBABWE_PHONE_RE = re.compile(r"^\+2637[1-9]\d{7}$")


def validate_zimbabwe_phone(value: str) -> str:
    normalized = str(value)
    if not ZIMBABWE_PHONE_RE.match(normalized):
        raise serializers.ValidationError(
            "Enter a valid Zimbabwean mobile number (e.g. +263771234567)."
        )
    return normalized


# ─── JWT Custom Claims ─────────────────────────────────────────────────────────

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Enriches the JWT payload with user id, role, and verification status."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"]        = user.role
        token["full_name"]   = user.full_name
        token["is_verified"] = user.is_verified
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        # Attach user snapshot alongside tokens
        data["user"] = UserSerializer(self.user).data
        return data


# ─── User Read Serializer ─────────────────────────────────────────────────────

class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    phone     = serializers.SerializerMethodField()

    class Meta:
        model  = User
        fields = [
            "id", "email", "phone", "first_name", "last_name", "full_name",
            "role", "avatar", "is_active", "is_verified", "created_at",
        ]
        read_only_fields = fields

    def get_full_name(self, obj) -> str:
        return obj.full_name

    def get_phone(self, obj) -> str:
        return str(obj.phone)


# ─── Registration ─────────────────────────────────────────────────────────────

class RegisterSerializer(serializers.Serializer):
    first_name        = serializers.CharField(max_length=100)
    last_name         = serializers.CharField(max_length=100)
    email             = serializers.EmailField()
    phone             = PhoneNumberField(region="ZW")
    password          = serializers.CharField(min_length=8, write_only=True)
    confirm_password  = serializers.CharField(write_only=True)
    role              = serializers.ChoiceField(choices=["FARMER", "CUSTOMER", "DRIVER"])

    def validate_email(self, value: str) -> str:
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate_phone(self, value) -> str:
        phone_str = str(value)
        if User.objects.filter(phone=phone_str).exists():
            raise serializers.ValidationError("An account with this phone number already exists.")
        validate_zimbabwe_phone(phone_str)
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("confirm_password"):
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return attrs

    def validate_password(self, value: str) -> str:
        if not any(c.isupper() for c in value):
            raise serializers.ValidationError("Password must contain at least one uppercase letter.")
        if not any(c.isdigit() for c in value):
            raise serializers.ValidationError("Password must contain at least one digit.")
        return value


# ─── Login ────────────────────────────────────────────────────────────────────

class EmailPasswordLoginSerializer(serializers.Serializer):
    email    = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class PhoneLoginSerializer(serializers.Serializer):
    """Step 1: Initiate phone-based OTP login."""
    phone = PhoneNumberField(region="ZW")

    def validate_phone(self, value):
        validate_zimbabwe_phone(str(value))
        return value


# ─── OTP ──────────────────────────────────────────────────────────────────────

class OTPRequestSerializer(serializers.Serializer):
    phone   = PhoneNumberField(region="ZW", required=False)
    email   = serializers.EmailField(required=False)
    purpose = serializers.ChoiceField(choices=OTPPurpose.choices)

    def validate(self, attrs):
        if not attrs.get("phone") and not attrs.get("email"):
            raise serializers.ValidationError("Provide either phone or email.")
        return attrs


class OTPVerifySerializer(serializers.Serializer):
    phone   = PhoneNumberField(region="ZW", required=False)
    email   = serializers.EmailField(required=False)
    code    = serializers.CharField(min_length=6, max_length=6)
    purpose = serializers.ChoiceField(choices=OTPPurpose.choices)

    def validate_code(self, value: str) -> str:
        if not value.isdigit():
            raise serializers.ValidationError("OTP must be 6 digits.")
        return value

    def validate(self, attrs):
        if not attrs.get("phone") and not attrs.get("email"):
            raise serializers.ValidationError("Provide either phone or email.")
        return attrs


# ─── Password ─────────────────────────────────────────────────────────────────

class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password     = serializers.CharField(min_length=8, write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return attrs


class ResetPasswordSerializer(serializers.Serializer):
    token            = serializers.CharField()
    new_password     = serializers.CharField(min_length=8, write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return attrs


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


# ─── Profile Update ───────────────────────────────────────────────────────────

class UpdateProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model  = User
        fields = ["first_name", "last_name", "avatar"]

    def validate_avatar(self, value):
        if value and value.size > 5 * 1024 * 1024:  # 5MB
            raise serializers.ValidationError("Avatar must be smaller than 5MB.")
        return value


# ─── FCM Token ────────────────────────────────────────────────────────────────

class FCMTokenSerializer(serializers.Serializer):
    fcm_token = serializers.CharField(max_length=500)


# ─── Address ──────────────────────────────────────────────────────────────────

class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model  = UserAddress
        fields = [
            "id", "label", "line1", "line2", "city",
            "province", "country", "latitude", "longitude",
            "is_default", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_latitude(self, value):
        if value is not None and not (-90 <= float(value) <= 90):
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value is not None and not (-180 <= float(value) <= 180):
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value


# ─── Token Refresh Response ───────────────────────────────────────────────────

class TokenRefreshResponseSerializer(serializers.Serializer):
    access  = serializers.CharField()
    refresh = serializers.CharField()


# ─── Social Auth ──────────────────────────────────────────────────────────────

class SocialAuthSerializer(serializers.Serializer):
    provider   = serializers.ChoiceField(choices=["google", "apple"])
    id_token   = serializers.CharField()
    role       = serializers.ChoiceField(choices=["FARMER", "CUSTOMER", "DRIVER"], required=False)
