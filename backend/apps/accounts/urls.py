"""
apps/accounts/urls.py
All authentication routes under /api/v1/auth/
"""

from django.urls import path
from rest_framework_simplejwt.views import TokenBlacklistView

from .views import (
    RegisterView,
    RequestOTPView,
    VerifyPhoneView,
    PhoneLoginInitiateView,
    PhoneLoginCompleteView,
    EmailPasswordLoginView,
    SocialAuthView,
    CustomTokenRefreshView,
    MeView,
    ChangePasswordView,
    ForgotPasswordView,
    ResetPasswordView,
    FCMTokenView,
    AddressListCreateView,
    AddressDetailView,
    SetDefaultAddressView,
)

urlpatterns = [
    # ─── Registration ─────────────────────────────────────────────────────────
    path("register/",            RegisterView.as_view(),            name="auth-register"),

    # ─── OTP ──────────────────────────────────────────────────────────────────
    path("otp/request/",         RequestOTPView.as_view(),          name="auth-otp-request"),
    path("otp/verify-phone/",    VerifyPhoneView.as_view(),         name="auth-otp-verify-phone"),

    # ─── Phone Login (2-step) ─────────────────────────────────────────────────
    path("login/phone/initiate/", PhoneLoginInitiateView.as_view(), name="auth-phone-login-initiate"),
    path("login/phone/complete/", PhoneLoginCompleteView.as_view(), name="auth-phone-login-complete"),

    # ─── Email/Password Login ─────────────────────────────────────────────────
    path("login/",               EmailPasswordLoginView.as_view(),  name="auth-login"),

    # ─── Social Auth ──────────────────────────────────────────────────────────
    path("social/",              SocialAuthView.as_view(),          name="auth-social"),

    # ─── JWT Token Management ─────────────────────────────────────────────────
    path("token/refresh/",       CustomTokenRefreshView.as_view(),  name="auth-token-refresh"),
    path("token/blacklist/",     TokenBlacklistView.as_view(),      name="auth-token-blacklist"),

    # ─── Current User ─────────────────────────────────────────────────────────
    path("me/",                  MeView.as_view(),                  name="auth-me"),

    # ─── Password ─────────────────────────────────────────────────────────────
    path("password/change/",     ChangePasswordView.as_view(),      name="auth-password-change"),
    path("password/forgot/",     ForgotPasswordView.as_view(),      name="auth-password-forgot"),
    path("password/reset/",      ResetPasswordView.as_view(),       name="auth-password-reset"),

    # ─── FCM Push Token ───────────────────────────────────────────────────────
    path("fcm-token/",           FCMTokenView.as_view(),            name="auth-fcm-token"),

    # ─── Addresses ────────────────────────────────────────────────────────────
    path("addresses/",                      AddressListCreateView.as_view(), name="auth-addresses"),
    path("addresses/<uuid:pk>/",            AddressDetailView.as_view(),     name="auth-address-detail"),
    path("addresses/<uuid:pk>/set-default/", SetDefaultAddressView.as_view(), name="auth-address-default"),
]
