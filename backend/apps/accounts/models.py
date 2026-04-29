"""
apps/accounts/models.py
Custom User model + OTP + Social token storage.
Every user has exactly ONE role: FARMER | CUSTOMER | DRIVER | ADMIN
"""

import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.utils import timezone
from phonenumber_field.modelfields import PhoneNumberField

from apps.core.models import BaseModel


# ─── User Role Choices ────────────────────────────────────────────────────────

class UserRole(models.TextChoices):
    FARMER   = "FARMER",   "Farmer"
    CUSTOMER = "CUSTOMER", "Customer"
    DRIVER   = "DRIVER",   "Driver"
    ADMIN    = "ADMIN",    "Admin"


# ─── Custom User Manager ──────────────────────────────────────────────────────

class UserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email)
        extra_fields.setdefault("role", UserRole.CUSTOMER)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("role", UserRole.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_verified", True)
        return self.create_user(email, password, **extra_fields)

    def get_by_phone(self, phone: str):
        return self.get(phone=phone)


# ─── User ─────────────────────────────────────────────────────────────────────

class User(AbstractBaseUser, PermissionsMixin):
    """
    Central user model. Role drives access across the entire platform.
    Phone is the primary identifier for Zimbabwe market.
    """

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email      = models.EmailField(unique=True, db_index=True)
    phone      = PhoneNumberField(unique=True, db_index=True, region="ZW")
    first_name = models.CharField(max_length=100)
    last_name  = models.CharField(max_length=100)
    role       = models.CharField(max_length=20, choices=UserRole.choices, default=UserRole.CUSTOMER, db_index=True)
    avatar     = models.ImageField(upload_to="avatars/", null=True, blank=True)

    # Auth status
    is_active   = models.BooleanField(default=True)
    is_staff    = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False, db_index=True)  # phone/email verified

    # Timestamps
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    # Device / push tokens (stored per user, updated on login)
    fcm_token = models.TextField(blank=True, default="")

    objects = UserManager()

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = ["phone", "first_name", "last_name"]

    class Meta:
        db_table = "accounts_user"
        verbose_name = "User"
        verbose_name_plural = "Users"
        indexes = [
            models.Index(fields=["role", "is_active"]),
            models.Index(fields=["email", "is_active"]),
        ]

    def __str__(self):
        return f"{self.full_name} <{self.email}> [{self.role}]"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_farmer(self) -> bool:
        return self.role == UserRole.FARMER

    @property
    def is_customer(self) -> bool:
        return self.role == UserRole.CUSTOMER

    @property
    def is_driver(self) -> bool:
        return self.role == UserRole.DRIVER

    @property
    def is_admin_user(self) -> bool:
        return self.role == UserRole.ADMIN


# ─── OTP ─────────────────────────────────────────────────────────────────────

class OTPPurpose(models.TextChoices):
    PHONE_VERIFY  = "PHONE_VERIFY",  "Phone Verification"
    LOGIN         = "LOGIN",         "Login"
    PASSWORD_RESET = "PASSWORD_RESET", "Password Reset"
    EMAIL_VERIFY  = "EMAIL_VERIFY",  "Email Verification"


class OTP(models.Model):
    """
    One-time password record.
    One active OTP per user per purpose at any time.
    """

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user        = models.ForeignKey(User, on_delete=models.CASCADE, related_name="otps")
    code        = models.CharField(max_length=6)
    purpose     = models.CharField(max_length=30, choices=OTPPurpose.choices, db_index=True)
    is_used     = models.BooleanField(default=False, db_index=True)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at  = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "accounts_otp"
        indexes = [
            models.Index(fields=["user", "purpose", "is_used"]),
        ]

    def __str__(self):
        return f"OTP({self.purpose}) for {self.user.email}"

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @property
    def is_valid(self) -> bool:
        return not self.is_used and not self.is_expired and self.attempt_count < 5

    def mark_used(self):
        self.is_used = True
        self.save(update_fields=["is_used"])

    def increment_attempt(self):
        self.attempt_count += 1
        self.save(update_fields=["attempt_count"])


# ─── Password Reset Token ─────────────────────────────────────────────────────

class PasswordResetToken(models.Model):
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_tokens")
    token      = models.CharField(max_length=64, unique=True, db_index=True)
    is_used    = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "accounts_password_reset_token"

    @property
    def is_valid(self) -> bool:
        return not self.is_used and timezone.now() <= self.expires_at


# ─── User Address ─────────────────────────────────────────────────────────────

class UserAddress(BaseModel):
    """
    Saved delivery addresses per customer.
    Multiple addresses allowed; one default per user.
    """

    user      = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label     = models.CharField(max_length=50, default="Home")  # Home, Work, Farm…
    line1     = models.CharField(max_length=255)
    line2     = models.CharField(max_length=255, blank=True)
    city      = models.CharField(max_length=100)
    province  = models.CharField(max_length=100, default="Harare")
    country   = models.CharField(max_length=100, default="Zimbabwe")
    latitude  = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_default = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = "accounts_user_address"
        constraints = [
            # Enforce at most one default address per user at the DB level
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="unique_default_address_per_user",
            )
        ]

    def __str__(self):
        return f"{self.label}: {self.line1}, {self.city}"

    def save(self, *args, **kwargs):
        # If this is being set as default, clear any existing default for user
        if self.is_default:
            UserAddress.objects.filter(user=self.user, is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)
