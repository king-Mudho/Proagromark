"""
apps/payments/views.py
All payment API views. Views are thin — delegate to services.
"""

import logging
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.authentication import BasicAuthentication
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsAdminUser
from apps.core.responses import success_response, created_response
from apps.core.utils import get_client_ip
from apps.orders.models import Order
from apps.core.exceptions import ResourceNotFound, PermissionDeniedError
from .serializers import (
    InitiatePaymentSerializer,
    PaymentSerializer,
    PaymentStatusSerializer,
    InitiateRefundSerializer,
    RefundSerializer,
    WebhookLogSerializer,
)
from .services import PaymentService
from .models import Payment, WebhookLog

logger = logging.getLogger("apps.payments")


# ─── Initiate Payment ─────────────────────────────────────────────────────────

class InitiatePaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=InitiatePaymentSerializer, tags=["Payments"])
    def post(self, request):
        serializer = InitiatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        # Load and authorize order
        try:
            order = Order.objects.select_related(
                "customer", "farmer__user"
            ).get(id=str(d["order_id"]))
        except Order.DoesNotExist:
            raise ResourceNotFound("Order", str(d["order_id"]))

        if str(order.customer_id) != str(request.user.id):
            raise PermissionDeniedError("You can only pay for your own orders.")

        payment = PaymentService.initiate(
            order=order,
            method=d["method"],
            user=request.user,
            mobile_number=d.get("mobile_number", ""),
            return_url=d.get("return_url", ""),
        )
        return created_response(
            data=PaymentSerializer(payment).data,
            message="Payment initiated. Follow the redirect URL to complete." if payment.paynow_redirect_url else "Payment initiated. Check your phone for the USSD prompt.",
        )


# ─── Payment Status ───────────────────────────────────────────────────────────

class PaymentStatusView(APIView):
    """Customer polls this to check if their payment has been confirmed."""
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Payments"])
    def get(self, request, order_id):
        payment = PaymentService.get_payment_for_order(str(order_id), request.user)
        data = {
            "payment_id":   str(payment.id),
            "status":       payment.status,
            "amount":       payment.amount,
            "is_confirmed": payment.is_confirmed,
            "redirect_url": payment.paynow_redirect_url or None,
            "order_id":     str(payment.order_id),
            "order_status": payment.order.status,
        }
        return success_response(data=PaymentStatusSerializer(data).data)


# ─── Payment Detail ───────────────────────────────────────────────────────────

class PaymentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Payments"])
    def get(self, request, order_id):
        payment = PaymentService.get_payment_for_order(str(order_id), request.user)
        return success_response(data=PaymentSerializer(payment).data)


# ─── Retry Payment ────────────────────────────────────────────────────────────

class RetryPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Payments"])
    def post(self, request, payment_id):
        try:
            payment = Payment.objects.select_related("order__customer", "order__farmer").get(
                id=payment_id, initiated_by=request.user
            )
        except Payment.DoesNotExist:
            raise ResourceNotFound("Payment", str(payment_id))

        retried = PaymentService.retry_payment(payment, request.user)
        return created_response(
            data=PaymentSerializer(retried).data,
            message="Payment retry initiated.",
        )


# ─── Paynow Webhook (result URL) ──────────────────────────────────────────────

class PaynowWebhookView(APIView):
    """
    Receives Paynow result URL callbacks.
    No authentication — verified by hash.
    CSRF exempt because this is a server-to-server callback.
    """
    permission_classes = []
    authentication_classes = []

    @extend_schema(tags=["Payments - Webhooks"], exclude=True)
    def post(self, request):
        ip = get_client_ip(request)
        success = PaymentService.process_paynow_webhook(
            raw_payload=request.data,
            headers=dict(request.headers),
            ip=ip,
        )
        # Always return 200 to Paynow — they retry on non-200
        return success_response(message="ok" if success else "received")


# ─── Paynow Return URL ────────────────────────────────────────────────────────

class PaynowReturnView(APIView):
    """
    Handles the customer being redirected back from Paynow after payment.
    Triggers a status poll and returns current payment state.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Payments"])
    def get(self, request):
        reference = request.query_params.get("ref")
        if not reference:
            from apps.core.responses import error_response
            return error_response("Missing payment reference.", status_code=400)

        try:
            payment = Payment.objects.select_related("order").get(
                reference=reference,
                initiated_by=request.user,
            )
        except Payment.DoesNotExist:
            raise ResourceNotFound("Payment", reference)

        # Trigger an immediate poll
        if payment.is_pending_confirmation:
            from .tasks import poll_single_payment
            poll_single_payment.delay(str(payment.id))

        return success_response(data=PaymentSerializer(payment).data)


# ─── Refunds (Admin only) ─────────────────────────────────────────────────────

class InitiateRefundView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(request=InitiateRefundSerializer, tags=["Payments - Admin"])
    def post(self, request):
        serializer = InitiateRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        try:
            payment = Payment.objects.get(id=str(d["payment_id"]))
        except Payment.DoesNotExist:
            raise ResourceNotFound("Payment", str(d["payment_id"]))

        refund = PaymentService.initiate_refund(
            payment=payment,
            amount=d["amount"],
            reason=d["reason"],
            user=request.user,
        )
        return created_response(
            data=RefundSerializer(refund).data,
            message="Refund initiated.",
        )


# ─── Webhook Logs (Admin) ─────────────────────────────────────────────────────

class WebhookLogListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Payments - Admin"])
    def get(self, request):
        from apps.core.pagination import StandardResultsPagination
        logs      = WebhookLog.objects.order_by("-created_at")
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(logs, request)
        return paginator.get_paginated_response(WebhookLogSerializer(page, many=True).data)
