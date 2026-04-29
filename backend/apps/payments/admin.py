"""apps/payments/admin.py"""
from django.contrib import admin
from .models import Payment, PaymentSplit, Refund, WebhookLog


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display  = ("reference", "order", "method", "status", "amount", "retry_count", "created_at")
    list_filter   = ("method", "status")
    search_fields = ("reference", "provider_reference", "order__reference")
    readonly_fields = ("id", "reference", "confirmed_at", "created_at", "updated_at")
    actions       = ["mark_as_paid"]

    @admin.action(description="Mark selected payments as PAID")
    def mark_as_paid(self, request, queryset):
        from .services import PaymentService
        for payment in queryset.exclude(status="PAID"):
            PaymentService.confirm_payment(payment)
        self.message_user(request, f"{queryset.count()} payment(s) confirmed.")


@admin.register(PaymentSplit)
class PaymentSplitAdmin(admin.ModelAdmin):
    list_display  = ("payment", "farmer", "gross_amount", "commission_amount", "net_farmer_amount", "payout_completed")
    list_filter   = ("payout_completed",)
    search_fields = ("payment__reference", "farmer__farm_name")
    readonly_fields = ("id", "created_at")


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display  = ("payment", "amount", "status", "initiated_by", "created_at")
    list_filter   = ("status",)
    search_fields = ("payment__reference",)
    readonly_fields = ("id", "created_at")


@admin.register(WebhookLog)
class WebhookLogAdmin(admin.ModelAdmin):
    list_display  = ("source", "payment_ref", "processed", "processing_error", "created_at")
    list_filter   = ("source", "processed")
    search_fields = ("payment_ref",)
    readonly_fields = ("id", "raw_payload", "headers", "created_at")
