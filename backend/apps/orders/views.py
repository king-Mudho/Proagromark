"""
apps/orders/views.py
All cart and order API views. Thin — delegate to services.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsCustomer, IsFarmer, IsOwnerOrAdmin
from apps.core.responses import success_response, created_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from apps.farmers.services import FarmerProfileService
from .serializers import (
    CartSerializer,
    CartAddItemSerializer,
    CartUpdateItemSerializer,
    CheckoutSerializer,
    CheckoutPreviewSerializer,
    OrderListSerializer,
    OrderDetailSerializer,
    OrderStatusUpdateSerializer,
    OrderNoteSerializer,
    CreateOrderNoteSerializer,
)
from .services import CartService, OrderService


# ─── Cart ──────────────────────────────────────────────────────────────────────

class CartView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Cart"])
    def get(self, request):
        cart = CartService.get_or_create_cart(request.user)
        return success_response(data=CartSerializer(cart, context={"request": request}).data)

    @extend_schema(request=CartAddItemSerializer, tags=["Cart"])
    def post(self, request):
        """Add or increment an item in the cart."""
        serializer = CartAddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d    = serializer.validated_data
        item = CartService.add_item(request.user, str(d["product_id"]), d["quantity"])
        cart = CartService.get_or_create_cart(request.user)
        return created_response(
            data=CartSerializer(cart, context={"request": request}).data,
            message="Item added to cart.",
        )

    @extend_schema(tags=["Cart"])
    def delete(self, request):
        """Clear the entire cart."""
        CartService.clear_cart(request.user)
        return no_content_response()


class CartItemView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(request=CartUpdateItemSerializer, tags=["Cart"])
    def patch(self, request, item_id):
        """Update quantity of a specific cart item."""
        serializer = CartUpdateItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        CartService.update_item(request.user, str(item_id), serializer.validated_data["quantity"])
        cart = CartService.get_or_create_cart(request.user)
        return success_response(data=CartSerializer(cart, context={"request": request}).data)

    @extend_schema(tags=["Cart"])
    def delete(self, request, item_id):
        """Remove a specific item from the cart."""
        CartService.remove_item(request.user, str(item_id))
        cart = CartService.get_or_create_cart(request.user)
        return success_response(
            data=CartSerializer(cart, context={"request": request}).data,
            message="Item removed.",
        )


class CartPreviewView(APIView):
    """Returns calculated totals before the customer confirms checkout."""
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Cart"])
    def get(self, request):
        preview = CartService.calculate_preview(request.user)
        return success_response(data=CheckoutPreviewSerializer(preview).data)


# ─── Checkout ─────────────────────────────────────────────────────────────────

class CheckoutView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(request=CheckoutSerializer, tags=["Orders"])
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        order = OrderService.checkout(
            customer=request.user,
            delivery_address_id=str(d["delivery_address_id"]),
            delivery_notes=d.get("delivery_notes", ""),
            notes=d.get("notes", ""),
        )
        return created_response(
            data=OrderDetailSerializer(order, context={"request": request}).data,
            message="Order placed successfully.",
        )


# ─── Customer Orders ──────────────────────────────────────────────────────────

class CustomerOrderListView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Orders - Customer"])
    def get(self, request):
        status_filter = request.query_params.get("status")
        qs            = OrderService.get_customer_orders(request.user, status=status_filter)
        paginator     = StandardResultsPagination()
        page          = paginator.paginate_queryset(qs, request)
        data          = OrderListSerializer(page, many=True).data
        return paginator.get_paginated_response(data)


class CustomerOrderDetailView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(tags=["Orders - Customer"])
    def get(self, request, order_id):
        order = OrderService.get_order_for_customer(str(order_id), request.user)
        return success_response(data=OrderDetailSerializer(order, context={"request": request}).data)


class CustomerCancelOrderView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @extend_schema(request=OrderStatusUpdateSerializer, tags=["Orders - Customer"])
    def post(self, request, order_id):
        order = OrderService.get_order_for_customer(str(order_id), request.user)
        serializer = OrderStatusUpdateSerializer(data={
            "status": "CANCELLED",
            "cancellation_reason": request.data.get("cancellation_reason", ""),
        })
        serializer.is_valid(raise_exception=True)
        updated = OrderService.customer_cancel(
            order=order,
            customer=request.user,
            reason=request.data.get("cancellation_reason", ""),
        )
        return success_response(
            data=OrderDetailSerializer(updated, context={"request": request}).data,
            message="Order cancelled.",
        )


# ─── Farmer Orders ────────────────────────────────────────────────────────────

class FarmerOrderListView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Orders - Farmer"])
    def get(self, request):
        farmer        = FarmerProfileService.get_profile(request.user)
        status_filter = request.query_params.get("status")
        qs            = OrderService.get_farmer_orders(farmer, status=status_filter)
        paginator     = StandardResultsPagination()
        page          = paginator.paginate_queryset(qs, request)
        data          = OrderListSerializer(page, many=True).data
        return paginator.get_paginated_response(data)


class FarmerOrderDetailView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Orders - Farmer"])
    def get(self, request, order_id):
        farmer = FarmerProfileService.get_profile(request.user)
        order  = OrderService.get_order_for_farmer(str(order_id), farmer)
        return success_response(data=OrderDetailSerializer(order, context={"request": request}).data)


class FarmerUpdateOrderStatusView(APIView):
    """Farmer accepts/rejects/processes/readies an order."""
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(request=OrderStatusUpdateSerializer, tags=["Orders - Farmer"])
    def post(self, request, order_id):
        farmer     = FarmerProfileService.get_profile(request.user)
        order      = OrderService.get_order_for_farmer(str(order_id), farmer)
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d          = serializer.validated_data

        updated = OrderService.transition_status(
            order=order,
            new_status=d["status"],
            user=request.user,
            note=d.get("note", ""),
            cancellation_reason=d.get("cancellation_reason", ""),
        )
        return success_response(
            data=OrderDetailSerializer(updated, context={"request": request}).data,
            message=f"Order status updated to {updated.status}.",
        )


class FarmerOrderNoteView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Orders - Farmer"])
    def get(self, request, order_id):
        farmer = FarmerProfileService.get_profile(request.user)
        order  = OrderService.get_order_for_farmer(str(order_id), farmer)
        notes  = order.notes.select_related("author").all()
        return success_response(data=OrderNoteSerializer(notes, many=True).data)

    @extend_schema(request=CreateOrderNoteSerializer, tags=["Orders - Farmer"])
    def post(self, request, order_id):
        farmer = FarmerProfileService.get_profile(request.user)
        order  = OrderService.get_order_for_farmer(str(order_id), farmer)
        ser    = CreateOrderNoteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        note   = OrderService.add_note(
            order=order,
            author=request.user,
            body=ser.validated_data["body"],
            visible_to_customer=ser.validated_data["is_visible_to_customer"],
        )
        return created_response(data=OrderNoteSerializer(note).data)
