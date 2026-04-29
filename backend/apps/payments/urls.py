"""apps/payments/urls.py"""
from django.urls import path
from .views import (
    InitiatePaymentView,
    PaymentStatusView,
    PaymentDetailView,
    RetryPaymentView,
    PaynowWebhookView,
    PaynowReturnView,
    InitiateRefundView,
    WebhookLogListView,
)

urlpatterns = [
    # Customer payment flows
    path("initiate/",                    InitiatePaymentView.as_view(),   name="payment-initiate"),
    path("order/<uuid:order_id>/",       PaymentDetailView.as_view(),     name="payment-detail"),
    path("order/<uuid:order_id>/status/", PaymentStatusView.as_view(),    name="payment-status"),
    path("<uuid:payment_id>/retry/",     RetryPaymentView.as_view(),      name="payment-retry"),
    path("return/",                      PaynowReturnView.as_view(),       name="payment-return"),

    # Webhooks (no auth — server-to-server)
    path("webhook/paynow/",              PaynowWebhookView.as_view(),     name="payment-webhook-paynow"),

    # Admin
    path("refund/",                      InitiateRefundView.as_view(),    name="payment-refund"),
    path("webhook-logs/",                WebhookLogListView.as_view(),    name="payment-webhook-logs"),
]
