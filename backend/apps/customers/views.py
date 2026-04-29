"""
apps/customers/views.py
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsCustomer
from apps.core.responses import success_response, created_response, no_content_response
from .serializers import (
    CustomerProfileSerializer,
    CustomerProfileUpdateSerializer,
    WishlistItemSerializer,
    WishlistToggleSerializer,
    SearchHistorySerializer,
    ProductReviewSerializer,
    CreateReviewSerializer,
)
from .services import (
    CustomerProfileService,
    WishlistService,
    SearchHistoryService,
    ReviewService,
)


class CustomerProfileView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Customer"])
    def get(self, request):
        profile = CustomerProfileService.get_profile(request.user)
        return success_response(data=CustomerProfileSerializer(profile).data)

    @extend_schema(request=CustomerProfileUpdateSerializer, tags=["Customer"])
    def patch(self, request):
        profile = CustomerProfileService.get_profile(request.user)
        serializer = CustomerProfileUpdateSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = CustomerProfileService.update_profile(profile, serializer.validated_data)
        return success_response(data=CustomerProfileSerializer(updated).data, message="Preferences updated.")


class WishlistView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Customer"])
    def get(self, request):
        profile = CustomerProfileService.get_profile(request.user)
        items   = WishlistService.get_wishlist(profile)
        return success_response(data=WishlistItemSerializer(items, many=True).data)

    @extend_schema(request=WishlistToggleSerializer, tags=["Customer"])
    def post(self, request):
        serializer = WishlistToggleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = CustomerProfileService.get_profile(request.user)
        result  = WishlistService.toggle(profile, str(serializer.validated_data["product_id"]))
        return success_response(data=result, message=f"Product {result['action']} wishlist.")


class SearchHistoryView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Customer"])
    def get(self, request):
        profile  = CustomerProfileService.get_profile(request.user)
        history  = SearchHistoryService.get_recent(profile)
        return success_response(data=SearchHistorySerializer(history, many=True).data)

    @extend_schema(tags=["Customer"])
    def delete(self, request):
        profile = CustomerProfileService.get_profile(request.user)
        SearchHistoryService.clear(profile)
        return no_content_response()


class ProductReviewCreateView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(request=CreateReviewSerializer, tags=["Customer"])
    def post(self, request):
        serializer = CreateReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = ReviewService.create_review(request.user, serializer.validated_data)
        return created_response(
            data=ProductReviewSerializer(review).data,
            message="Review submitted.",
        )
