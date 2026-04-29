"""
apps/drivers/serializers.py + apps/logistics/serializers.py (combined here for clarity)
"""

from rest_framework import serializers
from apps.accounts.serializers import UserSerializer
from apps.drivers.models import DriverProfile, DriverLocation, DriverEarning, DriverRating, VehicleType
from apps.logistics.models import Delivery, DeliveryEvent, DeliveryZone, DeliveryStatus


# ─── Driver Profile ───────────────────────────────────────────────────────────

class DriverProfileSerializer(serializers.ModelSerializer):
    user         = UserSerializer(read_only=True)
    display_name = serializers.CharField(source="display_name", read_only=True)
    has_location = serializers.BooleanField(read_only=True)

    class Meta:
        model  = DriverProfile
        fields = [
            "id", "user", "display_name",
            "vehicle_type", "vehicle_registration", "vehicle_color", "vehicle_make_model",
            "is_available", "is_online",
            "current_latitude", "current_longitude", "last_location_update",
            "total_deliveries", "total_earnings", "rating", "rating_count",
            "license_number", "is_verified",
            "has_location", "created_at",
        ]
        read_only_fields = [
            "id", "user", "display_name", "total_deliveries",
            "total_earnings", "rating", "rating_count", "is_verified",
            "has_location", "created_at",
        ]


class DriverProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DriverProfile
        fields = [
            "vehicle_type", "vehicle_registration", "vehicle_color",
            "vehicle_make_model", "license_number",
        ]

    def validate_vehicle_registration(self, value: str) -> str:
        return value.strip().upper()


class DriverPublicSerializer(serializers.ModelSerializer):
    """Safe public view — no location, no earnings."""
    name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model  = DriverProfile
        fields = [
            "id", "name", "vehicle_type", "vehicle_color",
            "vehicle_make_model", "vehicle_registration",
            "rating", "rating_count", "total_deliveries",
        ]
        read_only_fields = fields


class DriverAvailabilitySerializer(serializers.Serializer):
    is_available = serializers.BooleanField()
    is_online    = serializers.BooleanField(required=False)


class DriverLocationUpdateSerializer(serializers.Serializer):
    latitude  = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    accuracy  = serializers.FloatField(required=False, allow_null=True)
    speed_kmh = serializers.FloatField(required=False, allow_null=True)
    delivery_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_latitude(self, value):
        if not (-90 <= float(value) <= 90):
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if not (-180 <= float(value) <= 180):
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value


class DriverEarningSerializer(serializers.ModelSerializer):
    delivery_reference = serializers.CharField(source="delivery.order.reference", read_only=True)

    class Meta:
        model  = DriverEarning
        fields = [
            "id", "delivery_reference", "gross_fee",
            "platform_cut", "net_earning", "paid_out", "paid_out_at", "created_at",
        ]
        read_only_fields = fields


class DriverRatingCreateSerializer(serializers.Serializer):
    delivery_id = serializers.UUIDField()
    score       = serializers.IntegerField(min_value=1, max_value=5)
    comment     = serializers.CharField(required=False, allow_blank=True, max_length=500)


# ─── Delivery Zone ────────────────────────────────────────────────────────────

class DeliveryZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DeliveryZone
        fields = [
            "id", "name", "city", "province",
            "base_fee", "per_km_fee", "max_fee",
            "min_order_for_free_delivery", "estimated_minutes",
        ]
        read_only_fields = ["id"]


# ─── Delivery Event ───────────────────────────────────────────────────────────

class DeliveryEventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = DeliveryEvent
        fields = [
            "id", "from_status", "to_status", "note",
            "latitude", "longitude", "created_by_name", "created_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj) -> str | None:
        return obj.created_by.full_name if obj.created_by else "System"


# ─── Delivery ─────────────────────────────────────────────────────────────────

class DeliverySerializer(serializers.ModelSerializer):
    driver = DriverPublicSerializer(read_only=True)
    events = DeliveryEventSerializer(many=True, read_only=True)
    order_reference = serializers.CharField(source="order.reference", read_only=True)
    customer_name   = serializers.CharField(source="order.customer.full_name", read_only=True)
    farmer_name     = serializers.CharField(source="order.farmer.display_name", read_only=True)

    class Meta:
        model  = Delivery
        fields = [
            "id", "order_id", "order_reference",
            "driver", "zone", "status",
            "pickup_address", "pickup_latitude", "pickup_longitude",
            "dropoff_address", "dropoff_latitude", "dropoff_longitude",
            "delivery_fee", "driver_fee", "distance_km", "estimated_minutes",
            "tracking_notes", "proof_of_delivery",
            "assigned_at", "accepted_at", "picked_up_at",
            "in_transit_at", "delivered_at", "failed_at", "failure_reason",
            "customer_name", "farmer_name",
            "events", "created_at",
        ]
        read_only_fields = fields


class DeliveryStatusUpdateSerializer(serializers.Serializer):
    status         = serializers.ChoiceField(choices=[
        "ACCEPTED", "PICKED_UP", "IN_TRANSIT", "DELIVERED", "FAILED",
    ])
    note           = serializers.CharField(required=False, allow_blank=True, max_length=500)
    latitude       = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude      = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    failure_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("status") == "FAILED" and not attrs.get("failure_reason"):
            raise serializers.ValidationError(
                {"failure_reason": "A failure reason is required when marking a delivery as failed."}
            )
        return attrs


class AssignDriverSerializer(serializers.Serializer):
    driver_id    = serializers.UUIDField()
    delivery_fee = serializers.DecimalField(max_digits=8, decimal_places=2, required=False)
    driver_fee   = serializers.DecimalField(max_digits=8, decimal_places=2, required=False)
