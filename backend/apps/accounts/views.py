"""
apps/accounts/views.py
All authentication endpoints. Views are thin — delegate to services.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from drf_spectacular.utils import extend_schema, OpenApiResponse

from apps.core.responses import success_response, created_response, no_content_response
from .serializers import (
    RegisterSerializer,
    EmailPasswordLoginSerializer,
    PhoneLoginSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    UpdateProfileSerializer,
    FCMTokenSerializer,
    AddressSerializer,
    UserSerializer,
    SocialAuthSerializer,
)
from .services import (
    RegistrationService,
    OTPService,
    LoginService,
    generate_tokens_for_user,
    PasswordService,
    SocialAuthService,
    AddressService,
)

User = get_user_model()


# ─── Registration ─────────────────────────────────────────────────────────────

class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RegisterSerializer, tags=["Auth"])
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        user = RegistrationService.register(
            first_name=d["first_name"],
            last_name=d["last_name"],
            email=d["email"],
            phone=str(d["phone"]),
            password=d["password"],
            role=d["role"],
        )
        return created_response(
            data=UserSerializer(user).data,
            message="Account created. Please verify your phone number.",
        )


# ─── OTP ──────────────────────────────────────────────────────────────────────

class RequestOTPView(APIView):
    """
    Request an OTP for phone verification, login, or password reset.
    Rate-limited at nginx + Django level.
    """
    permission_classes = [AllowAny]

    @extend_schema(request=OTPRequestSerializer, tags=["Auth"])
    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        if d.get("phone"):
            try:
                user = User.objects.get(phone=str(d["phone"]), is_active=True)
                OTPService.create_and_send(user, d["purpose"], channel="sms")
            except User.DoesNotExist:
                pass  # Silent — never reveal phone existence
        elif d.get("email"):
            try:
                user = User.objects.get(email__iexact=d["email"], is_active=True)
                OTPService.create_and_send(user, d["purpose"], channel="email")
            except User.DoesNotExist:
                pass

        return success_response(message="If an account exists, an OTP has been sent.")


class VerifyPhoneView(APIView):
    """Verify phone number using OTP after registration."""
    permission_classes = [AllowAny]

    @extend_schema(request=OTPVerifySerializer, tags=["Auth"])
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        if d.get("phone"):
            lookup = {"phone": str(d["phone"])}
        else:
            lookup = {"email__iexact": d["email"]}

        try:
            user = User.objects.get(**lookup, is_active=True)
        except User.DoesNotExist:
            from apps.core.exceptions import PermissionDeniedError
            raise PermissionDeniedError("Invalid verification details.")

        user = LoginService.verify_phone(user, d["code"])
        return success_response(
            data=generate_tokens_for_user(user),
            message="Phone number verified successfully.",
        )


class PhoneLoginInitiateView(APIView):
    """Step 1: Send OTP to phone for login."""
    permission_classes = [AllowAny]

    @extend_schema(request=PhoneLoginSerializer, tags=["Auth"])
    def post(self, request):
        serializer = PhoneLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        LoginService.initiate_phone_login(serializer.validated_data["phone"])
        return success_response(message="OTP sent. Please check your phone.")


class PhoneLoginCompleteView(APIView):
    """Step 2: Verify OTP and return tokens."""
    permission_classes = [AllowAny]

    @extend_schema(request=OTPVerifySerializer, tags=["Auth"])
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        tokens = LoginService.complete_phone_login(
            phone=str(d["phone"]),
            code=d["code"],
        )
        return success_response(data=tokens, message="Login successful.")


# ─── Email/Password Login ─────────────────────────────────────────────────────

class EmailPasswordLoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=EmailPasswordLoginSerializer, tags=["Auth"])
    def post(self, request):
        serializer = EmailPasswordLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        tokens = LoginService.login_email_password(
            email=d["email"],
            password=d["password"],
            request=request,
        )
        return success_response(data=tokens, message="Login successful.")


# ─── Social Auth ──────────────────────────────────────────────────────────────

class SocialAuthView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=SocialAuthSerializer, tags=["Auth"])
    def post(self, request):
        serializer = SocialAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        if d["provider"] == "google":
            tokens = SocialAuthService.authenticate_google(
                id_token=d["id_token"],
                role=d.get("role", "CUSTOMER"),
            )
        else:
            from apps.core.exceptions import BusinessRuleViolation
            raise BusinessRuleViolation("Apple Sign-In is not yet supported.")

        return success_response(data=tokens, message="Social login successful.")


# ─── Token Refresh (override to standardize response) ─────────────────────────

class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])
        return success_response(data=serializer.validated_data, message="Token refreshed.")


# ─── Current User ─────────────────────────────────────────────────────────────

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Auth"])
    def get(self, request):
        return success_response(data=UserSerializer(request.user).data)

    @extend_schema(request=UpdateProfileSerializer, tags=["Auth"])
    def patch(self, request):
        serializer = UpdateProfileSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=UserSerializer(request.user).data,
            message="Profile updated.",
        )


# ─── Password ─────────────────────────────────────────────────────────────────

class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, tags=["Auth"])
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        PasswordService.change_password(
            request.user, d["current_password"], d["new_password"]
        )
        return success_response(message="Password changed successfully.")


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ForgotPasswordSerializer, tags=["Auth"])
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordService.initiate_reset(serializer.validated_data["email"])
        return success_response(
            message="If an account with that email exists, a reset link has been sent."
        )


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ResetPasswordSerializer, tags=["Auth"])
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        PasswordService.complete_reset(d["token"], d["new_password"])
        return success_response(message="Password reset successfully. Please log in.")


# ─── FCM Token ────────────────────────────────────────────────────────────────

class FCMTokenView(APIView):
    """Update user's Firebase push token on app open / token refresh."""
    permission_classes = [IsAuthenticated]

    @extend_schema(request=FCMTokenSerializer, tags=["Auth"])
    def post(self, request):
        serializer = FCMTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.fcm_token = serializer.validated_data["fcm_token"]
        request.user.save(update_fields=["fcm_token"])
        return success_response(message="Push token updated.")


# ─── Addresses ────────────────────────────────────────────────────────────────

class AddressListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Auth"])
    def get(self, request):
        addresses = AddressService.list_addresses(request.user)
        return success_response(data=AddressSerializer(addresses, many=True).data)

    @extend_schema(request=AddressSerializer, tags=["Auth"])
    def post(self, request):
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = AddressService.create_address(request.user, serializer.validated_data)
        return created_response(data=AddressSerializer(address).data)


class AddressDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AddressSerializer, tags=["Auth"])
    def patch(self, request, pk):
        from apps.accounts.models import UserAddress
        from apps.core.exceptions import ResourceNotFound
        try:
            address = UserAddress.objects.get(id=pk, user=request.user, is_active=True)
        except UserAddress.DoesNotExist:
            raise ResourceNotFound("Address")
        serializer = AddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=AddressSerializer(address).data)

    @extend_schema(tags=["Auth"])
    def delete(self, request, pk):
        AddressService.delete_address(request.user, pk)
        return no_content_response()


class SetDefaultAddressView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Auth"])
    def post(self, request, pk):
        address = AddressService.set_default(request.user, pk)
        return success_response(
            data=AddressSerializer(address).data,
            message="Default address updated.",
        )
