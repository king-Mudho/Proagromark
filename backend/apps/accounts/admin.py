from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django import forms

from .models import User, OTP, UserAddress, PasswordResetToken


# ─── Custom Forms (REMOVE username dependency) ───────────────────────────────

class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "phone", "first_name", "last_name", "role")


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


# ─── Admin ───────────────────────────────────────────────────────────────────

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    list_display  = ("email", "full_name", "phone", "role", "is_verified", "is_active", "created_at")
    list_filter   = ("role", "is_verified", "is_active", "is_staff")
    search_fields = ("email", "first_name", "last_name", "phone")
    ordering      = ("-created_at",)
    readonly_fields = ("id", "created_at", "updated_at", "last_login_ip")

    # 🔥 IMPORTANT: remove username completely
    fieldsets = (
        ("Identity",  {"fields": ("id", "email", "phone", "first_name", "last_name", "avatar")}),
        ("Role",      {"fields": ("role",)}),
        ("Auth",      {"fields": ("password", "is_verified", "is_active", "is_staff", "is_superuser")}),
        ("Meta",      {"fields": ("fcm_token", "last_login_ip", "created_at", "updated_at")}),
        ("Permissions", {"fields": ("groups", "user_permissions")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "phone", "first_name", "last_name", "role", "password1", "password2"),
        }),
    )


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display  = ("user", "purpose", "is_used", "attempt_count", "created_at", "expires_at")
    list_filter   = ("purpose", "is_used")
    search_fields = ("user__email", "user__phone")
    readonly_fields = ("id", "created_at")


@admin.register(UserAddress)
class UserAddressAdmin(admin.ModelAdmin):
    list_display  = ("user", "label", "city", "province", "is_default", "is_active")
    list_filter   = ("province", "is_default", "is_active")
    search_fields = ("user__email", "line1", "city")


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(admin.ModelAdmin):
    list_display  = ("user", "is_used", "created_at", "expires_at")
    search_fields = ("user__email",)
    readonly_fields = ("id", "token", "created_at")