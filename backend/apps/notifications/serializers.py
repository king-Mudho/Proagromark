"""
apps/notifications/serializers.py
"""

from rest_framework import serializers
from .models import Notification, NotificationDelivery, NotificationTemplate


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Notification
        fields = [
            "id", "type", "title", "body",
            "is_read", "read_at", "metadata", "deep_link", "created_at",
        ]
        read_only_fields = fields


class NotificationDeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model  = NotificationDelivery
        fields = ["id", "channel", "status", "recipient", "error", "retry_count", "created_at"]
        read_only_fields = fields


class MarkReadSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )
    mark_all = serializers.BooleanField(default=False)
