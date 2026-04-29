"""
apps/farmers/views.py
All farmer-facing API views. Thin — delegate to services.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import filters
from rest_framework.generics import ListAPIView
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsFarmer, IsApprovedFarmer, IsAdminUser
from apps.core.responses import success_response, created_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from .serializers import (
    FarmerProfileSerializer,
    FarmerProfileUpdateSerializer,
    FarmerPublicSerializer,
    KYCSubmitSerializer,
    KYCReviewSerializer,
    BankDetailsSerializer,
    FarmerPayoutSerializer,
    FarmerRatingSerializer,
    FarmerDashboardSerializer,
)
from .services import (
    FarmerProfileService,
    KYCService,
    BankDetailsService,
    PayoutService,
)
from .models import FarmerProfile


# ─── Farmer Profile (self) ────────────────────────────────────────────────────

class FarmerProfileView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        return success_response(data=FarmerProfileSerializer(profile).data)

    @extend_schema(request=FarmerProfileUpdateSerializer, tags=["Farmer"])
    def patch(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        serializer = FarmerProfileUpdateSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = FarmerProfileService.update_profile(profile, serializer.validated_data)
        return success_response(
            data=FarmerProfileSerializer(updated).data,
            message="Profile updated.",
        )


# ─── Farmer Dashboard Stats ───────────────────────────────────────────────────

class FarmerDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        stats   = FarmerProfileService.get_dashboard_stats(profile)
        return success_response(data=FarmerDashboardSerializer(stats).data)


# ─── KYC ──────────────────────────────────────────────────────────────────────

class KYCSubmitView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]
    parser_classes = [
        __import__("rest_framework.parsers", fromlist=["MultiPartParser"]).MultiPartParser,
        __import__("rest_framework.parsers", fromlist=["FormParser"]).FormParser,
    ]

    @extend_schema(request=KYCSubmitSerializer, tags=["Farmer - KYC"])
    def post(self, request):
        serializer = KYCSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile = FarmerProfileService.get_profile(request.user)
        updated = KYCService.submit_kyc(profile, serializer.validated_data)

        return success_response(
            data=FarmerProfileSerializer(updated).data,
            message="KYC documents submitted. You'll be notified once reviewed.",
        )


class KYCStatusView(APIView):
    """Farmer polling their own KYC status."""
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer - KYC"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        return success_response(data={
            "kyc_status":           profile.kyc_status,
            "kyc_rejection_reason": profile.kyc_rejection_reason,
            "kyc_submitted_at":     profile.kyc_submitted_at,
            "kyc_reviewed_at":      profile.kyc_reviewed_at,
        })


class KYCReviewView(APIView):
    """Admin reviews a farmer's KYC submission."""
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(request=KYCReviewSerializer, tags=["Admin - KYC"])
    def post(self, request, farmer_id):
        try:
            profile = FarmerProfile.all_objects.select_related("user").get(id=farmer_id)
        except FarmerProfile.DoesNotExist:
            from apps.core.exceptions import ResourceNotFound
            raise ResourceNotFound("FarmerProfile", str(farmer_id))

        serializer = KYCReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        updated = KYCService.review_kyc(
            farmer=profile,
            action=d["action"],
            rejection_reason=d.get("rejection_reason", ""),
            reviewed_by=request.user,
        )
        return success_response(
            data=FarmerProfileSerializer(updated).data,
            message=f"KYC {d['action'].lower()}d.",
        )


# ─── Public Farmer Directory ──────────────────────────────────────────────────

class FarmerListView(ListAPIView):
    """Public endpoint — lists approved farmers for the marketplace."""
    serializer_class   = FarmerPublicSerializer
    pagination_class   = StandardResultsPagination
    permission_classes = [AllowAny]
    filter_backends    = [filters.SearchFilter, filters.OrderingFilter]
    search_fields      = ["farm_name", "farm_location", "province"]
    ordering_fields    = ["rating", "created_at", "total_products"]
    ordering           = ["-rating"]

    def get_queryset(self):
        return (
            FarmerProfile.objects
            .select_related("user")
            .filter(
                kyc_status="APPROVED",
                is_active=True,
                is_accepting_orders=True,
            )
        )


class FarmerPublicDetailView(APIView):
    """Public detail page for a single farmer."""
    permission_classes = [AllowAny]

    @extend_schema(tags=["Public"])
    def get(self, request, farmer_id):
        profile = FarmerProfileService.get_public_profile(str(farmer_id))
        return success_response(data=FarmerPublicSerializer(profile).data)


# ─── Bank Details ─────────────────────────────────────────────────────────────

class BankDetailsView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        details = BankDetailsService.get_or_none(profile)
        if details is None:
            return success_response(data=None, message="No bank details on file.")
        return success_response(data=BankDetailsSerializer(details).data)

    @extend_schema(request=BankDetailsSerializer, tags=["Farmer"])
    def put(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        serializer = BankDetailsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        details = BankDetailsService.upsert(profile, serializer.validated_data)
        return success_response(
            data=BankDetailsSerializer(details).data,
            message="Bank details saved.",
        )


# ─── Payouts ──────────────────────────────────────────────────────────────────

class FarmerPayoutListView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        payouts = PayoutService.list_payouts(profile)
        return success_response(data=FarmerPayoutSerializer(payouts, many=True).data)


# ─── Ratings ──────────────────────────────────────────────────────────────────

class FarmerRatingsView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        from .models import FarmerRating
        ratings = FarmerRating.objects.filter(farmer=profile).select_related("customer").order_by("-created_at")
        return success_response(data=FarmerRatingSerializer(ratings, many=True).data)


# ─── Accepting Orders Toggle ──────────────────────────────────────────────────

class AcceptingOrdersView(APIView):
    """
    GET  /farmers/accepting-orders/  → current is_accepting_orders state
    POST /farmers/accepting-orders/  → toggle on/off
    """
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Farmer"])
    def get(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        return success_response(data={"is_accepting_orders": profile.is_accepting_orders})

    @extend_schema(tags=["Farmer"])
    def post(self, request):
        profile = FarmerProfileService.get_profile(request.user)
        accepting = request.data.get("is_accepting_orders")
        if accepting is None:
            from apps.core.exceptions import BusinessRuleViolation
            raise BusinessRuleViolation("is_accepting_orders field is required.")
        profile.is_accepting_orders = bool(accepting)
        profile.save(update_fields=["is_accepting_orders", "updated_at"])
        return success_response(
            data={"is_accepting_orders": profile.is_accepting_orders},
            message="Availability updated.",
        )
