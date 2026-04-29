"""apps/admin_panel/admin.py"""
from django.contrib import admin
from .models import DailySnapshot, PlatformConfig, AdminActionLog


@admin.register(DailySnapshot)
class DailySnapshotAdmin(admin.ModelAdmin):
    list_display  = (
        "date", "gross_revenue", "platform_commission",
        "orders_placed", "orders_delivered", "new_users",
    )
    list_filter   = ("date",)
    readonly_fields = [f.name for f in DailySnapshot._meta.fields]
    ordering      = ("-date",)


@admin.register(PlatformConfig)
class PlatformConfigAdmin(admin.ModelAdmin):
    list_display  = ("key", "value", "data_type", "is_public", "updated_at")
    list_filter   = ("data_type", "is_public")
    search_fields = ("key", "value", "description")
    readonly_fields = ("updated_at",)


@admin.register(AdminActionLog)
class AdminActionLogAdmin(admin.ModelAdmin):
    list_display  = ("admin", "action", "target_type", "target_id", "ip_address", "created_at")
    list_filter   = ("action",)
    search_fields = ("admin__email", "action", "target_id")
    readonly_fields = ("id", "created_at")
