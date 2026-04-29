"""
apps/notifications/views.py
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from drf_spectacular.utils import extend_schema

from apps.core.responses import success_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from .models import Notification
from .serializers import NotificationSerializer, MarkReadSerializer


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Notifications"])
    def get(self, request):
        unread_only = request.query_params.get("unread") == "true"
        qs = Notification.objects.filter(user=request.user)
        if unread_only:
            qs = qs.filter(is_read=False)
        qs = qs.order_by("-created_at")
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(NotificationSerializer(page, many=True).data)


class UnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Notifications"])
    def get(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return success_response(data={"unread_count": count})


class MarkNotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=MarkReadSerializer, tags=["Notifications"])
    def post(self, request):
        ser = MarkReadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d   = ser.validated_data

        now = timezone.now()
        if d.get("mark_all"):
            updated = Notification.objects.filter(
                user=request.user, is_read=False
            ).update(is_read=True, read_at=now)
        else:
            ids     = d.get("notification_ids", [])
            updated = Notification.objects.filter(
                user=request.user, id__in=[str(i) for i in ids], is_read=False
            ).update(is_read=True, read_at=now)

        return success_response(
            data={"marked_read": updated},
            message=f"{updated} notification(s) marked as read.",
        )


class NotificationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Notifications"])
    def get(self, request, notification_id):
        from apps.core.exceptions import ResourceNotFound
        try:
            notif = Notification.objects.get(id=notification_id, user=request.user)
        except Notification.DoesNotExist:
            raise ResourceNotFound("Notification")
        notif.mark_read()
        return success_response(data=NotificationSerializer(notif).data)

    @extend_schema(tags=["Notifications"])
    def delete(self, request, notification_id):
        from apps.core.exceptions import ResourceNotFound
        try:
            notif = Notification.objects.get(id=notification_id, user=request.user)
        except Notification.DoesNotExist:
            raise ResourceNotFound("Notification")
        notif.soft_delete()
        return no_content_response()
