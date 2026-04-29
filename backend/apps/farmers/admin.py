from django.contrib import admin
from .models import FarmerProfile, FarmerBankDetails, FarmerRating, FarmerPayout


@admin.register(FarmerProfile)
class FarmerProfileAdmin(admin.ModelAdmin):
    list_display  = ("display_name", "user", "kyc_status", "rating", "total_orders", "is_active")
    list_filter   = ("kyc_status", "province", "is_accepting_orders", "is_active")
    search_fields = ("farm_name", "user__email", "user__phone")
    readonly_fields = ("id", "total_products", "total_orders", "total_sales_amount", "rating", "rating_count", "created_at")
    fieldsets = (
        ("Identity",    {"fields": ("id", "user", "farm_name", "farm_description", "farm_location", "province", "farm_size_hectares", "farm_image")}),
        ("KYC",         {"fields": ("kyc_status", "kyc_submitted_at", "kyc_reviewed_at", "kyc_reviewed_by", "kyc_rejection_reason", "id_document", "id_document_type", "business_registration")}),
        ("Stats",       {"fields": ("total_products", "total_orders", "total_sales_amount", "rating", "rating_count")}),
        ("Settings",    {"fields": ("is_accepting_orders", "is_active")}),
    )
    actions = ["approve_kyc", "reject_kyc"]

    @admin.action(description="Approve selected farmers' KYC")
    def approve_kyc(self, request, queryset):
        from .services import KYCService
        from .models import KYCStatus
        for farmer in queryset.filter(kyc_status=KYCStatus.PENDING):
            KYCService.review_kyc(farmer, "APPROVE", "", request.user)
        self.message_user(request, f"{queryset.count()} KYC(s) approved.")

    @admin.action(description="Reject selected farmers' KYC")
    def reject_kyc(self, request, queryset):
        # In production, you'd open a dialog for the reason
        self.message_user(request, "Use the detail view to reject with a reason.", level="warning")


@admin.register(FarmerBankDetails)
class FarmerBankDetailsAdmin(admin.ModelAdmin):
    list_display  = ("farmer", "bank_name", "account_name", "is_verified")
    list_filter   = ("is_verified",)
    search_fields = ("farmer__farm_name", "bank_name", "account_name")


@admin.register(FarmerRating)
class FarmerRatingAdmin(admin.ModelAdmin):
    list_display  = ("farmer", "customer", "score", "created_at")
    list_filter   = ("score",)
    search_fields = ("farmer__farm_name", "customer__email")
    readonly_fields = ("id", "created_at")


@admin.register(FarmerPayout)
class FarmerPayoutAdmin(admin.ModelAdmin):
    list_display  = ("reference", "farmer", "net_amount", "status", "period_start", "period_end")
    list_filter   = ("status",)
    search_fields = ("reference", "farmer__farm_name")
    readonly_fields = ("id", "reference", "created_at")
