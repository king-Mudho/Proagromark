"""apps/notifications/admin.py"""
from django.contrib import admin
from .models import Notification, NotificationTemplate, NotificationDelivery


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display  = ("title", "user", "type", "is_read", "created_at")
    list_filter   = ("type", "is_read")
    search_fields = ("user__email", "title", "body")
    readonly_fields = ("id", "created_at", "updated_at", "read_at")


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display  = ("event_type", "channel", "is_active")
    list_filter   = ("channel", "is_active")
    search_fields = ("event_type", "body")
    list_editable = ("is_active",)


@admin.register(NotificationDelivery)
class NotificationDeliveryAdmin(admin.ModelAdmin):
    list_display  = ("user", "channel", "status", "retry_count", "recipient", "created_at")
    list_filter   = ("channel", "status")
    search_fields = ("user__email", "recipient", "provider_id")
    readonly_fields = ("id", "created_at")
