"""
apps/logistics/views.py
Admin logistics management: delivery list, assign driver, track, zones.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsAdminUser
from apps.core.responses import success_response, created_response
from apps.core.pagination import StandardResultsPagination
from apps.core.exceptions import ResourceNotFound
from apps.drivers.models import DriverProfile
from .serializers import (
    DeliverySerializer,
    AssignDriverSerializer,
    DeliveryZoneSerializer,
    DriverPublicSerializer,
)
from .services import DeliveryService
from .models import Delivery, DeliveryZone


# ─── Admin Delivery List ──────────────────────────────────────────────────────

class AdminDeliveryListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Logistics"])
    def get(self, request):
        filters = {
            "status":      request.query_params.get("status"),
            "driver_id":   request.query_params.get("driver_id"),
            "unassigned":  request.query_params.get("unassigned") == "true",
        }
        qs        = DeliveryService.list_all_deliveries(filters)
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(DeliverySerializer(page, many=True).data)


# ─── Admin Delivery Detail ────────────────────────────────────────────────────

class AdminDeliveryDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Logistics"])
    def get(self, request, delivery_id):
        try:
            delivery = Delivery.all_objects.select_related(
                "order__customer", "order__farmer__user",
                "order__delivery_address", "driver__user", "zone",
            ).prefetch_related("events__created_by").get(id=delivery_id)
        except Delivery.DoesNotExist:
            raise ResourceNotFound("Delivery", str(delivery_id))
        return success_response(data=DeliverySerializer(delivery).data)


# ─── Assign Driver ────────────────────────────────────────────────────────────

class AssignDriverView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(request=AssignDriverSerializer, tags=["Admin - Logistics"])
    def post(self, request, delivery_id):
        try:
            delivery = Delivery.objects.get(id=delivery_id)
        except Delivery.DoesNotExist:
            raise ResourceNotFound("Delivery", str(delivery_id))

        ser = AssignDriverSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d   = ser.validated_data

        try:
            driver = DriverProfile.objects.get(id=str(d["driver_id"]), is_active=True)
        except DriverProfile.DoesNotExist:
            raise ResourceNotFound("DriverProfile", str(d["driver_id"]))

        updated = DeliveryService.assign_driver(
            delivery=delivery,
            driver=driver,
            admin_user=request.user,
            delivery_fee=d.get("delivery_fee"),
            driver_fee=d.get("driver_fee"),
        )
        return success_response(
            data=DeliverySerializer(updated).data,
            message=f"Driver {driver.display_name} assigned.",
        )


# ─── Reassign Driver ──────────────────────────────────────────────────────────

class ReassignDriverView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(request=AssignDriverSerializer, tags=["Admin - Logistics"])
    def post(self, request, delivery_id):
        try:
            delivery = Delivery.objects.get(id=delivery_id)
        except Delivery.DoesNotExist:
            raise ResourceNotFound("Delivery", str(delivery_id))

        ser = AssignDriverSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        try:
            new_driver = DriverProfile.objects.get(
                id=str(ser.validated_data["driver_id"]), is_active=True
            )
        except DriverProfile.DoesNotExist:
            raise ResourceNotFound("DriverProfile")

        updated = DeliveryService.reassign_driver(delivery, new_driver, request.user)
        return success_response(
            data=DeliverySerializer(updated).data,
            message=f"Delivery reassigned to {new_driver.display_name}.",
        )


# ─── Available Drivers ────────────────────────────────────────────────────────

class AvailableDriversView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["Admin - Logistics"])
    def get(self, request):
        drivers = DeliveryService.list_available_drivers(
            zone_city=request.query_params.get("city")
        )
        return success_response(
            data=DriverPublicSerializer(drivers, many=True).data
        )


# ─── Delivery Tracking (public for customer) ──────────────────────────────────

class DeliveryTrackingView(APIView):
    """Customer views their active delivery tracking."""
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Logistics - Tracking"])
    def get(self, request, order_id):
        from apps.orders.models import Order
        try:
            order = Order.objects.get(id=order_id, customer=request.user)
        except Order.DoesNotExist:
            raise ResourceNotFound("Order", str(order_id))

        if not hasattr(order, "delivery"):
            from apps.core.responses import error_response
            return error_response("No delivery has been created for this order yet.", status_code=404)

        delivery = order.delivery
        data = DeliverySerializer(delivery).data

        # Include driver real-time location if in transit
        if delivery.driver and delivery.status in ("IN_TRANSIT", "PICKED_UP"):
            data["driver_latitude"]  = str(delivery.driver.current_latitude or "")
            data["driver_longitude"] = str(delivery.driver.current_longitude or "")
            data["driver_last_seen"] = (
                delivery.driver.last_location_update.isoformat()
                if delivery.driver.last_location_update else None
            )

        return success_response(data=data)


# ─── Delivery Zones ───────────────────────────────────────────────────────────

class DeliveryZoneListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Logistics"])
    def get(self, request):
        zones = DeliveryZone.objects.filter(is_active=True).order_by("city", "name")
        return success_response(data=DeliveryZoneSerializer(zones, many=True).data)
