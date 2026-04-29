"""apps/drivers/admin.py"""
from django.contrib import admin
from .models import DriverProfile, DriverEarning, DriverRating


@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display   = (
        "display_name", "vehicle_type", "vehicle_registration",
        "is_available", "is_online", "is_verified",
        "rating", "total_deliveries",
    )
    list_filter    = ("vehicle_type", "is_available", "is_online", "is_verified")
    list_editable  = ("is_available", "is_verified")
    search_fields  = (
        "user__email", "user__first_name", "user__last_name",
        "vehicle_registration",
    )
    readonly_fields = (
        "id", "total_deliveries", "total_earnings",
        "rating", "rating_count", "created_at",
    )


@admin.register(DriverEarning)
class DriverEarningAdmin(admin.ModelAdmin):
    list_display  = ("driver", "net_earning", "paid_out", "paid_out_at", "created_at")
    list_filter   = ("paid_out",)
    search_fields = ("driver__user__email",)
    readonly_fields = ("id", "created_at")


@admin.register(DriverRating)
class DriverRatingAdmin(admin.ModelAdmin):
    list_display  = ("driver", "customer", "score", "created_at")
    list_filter   = ("score",)
    search_fields = ("driver__user__email", "customer__email")
    readonly_fields = ("id", "created_at")
