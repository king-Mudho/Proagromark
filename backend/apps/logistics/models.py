"""
apps/logistics/models.py

Delivery system:
  - DeliveryZone     — geographic delivery area config with fee
  - Delivery         — one-to-one with Order; tracks driver assignment and delivery lifecycle
  - DeliveryEvent    — immutable event log for every status change
"""

import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from apps.core.models import BaseModel, ActiveManager


# ─── Delivery Status ──────────────────────────────────────────────────────────

class DeliveryStatus(models.TextChoices):
    PENDING     = "PENDING",    "Pending Assignment"
    ASSIGNED    = "ASSIGNED",   "Driver Assigned"
    ACCEPTED    = "ACCEPTED",   "Driver Accepted"
    PICKED_UP   = "PICKED_UP",  "Picked Up"
    IN_TRANSIT  = "IN_TRANSIT", "In Transit"
    DELIVERED   = "DELIVERED",  "Delivered"
    FAILED      = "FAILED",     "Failed"
    REASSIGNED  = "REASSIGNED", "Reassigned"


# Valid delivery status transitions
DELIVERY_TRANSITIONS: dict[str, list[str]] = {
    "PENDING":    ["ASSIGNED"],
    "ASSIGNED":   ["ACCEPTED", "REASSIGNED"],
    "ACCEPTED":   ["PICKED_UP", "REASSIGNED"],
    "PICKED_UP":  ["IN_TRANSIT"],
    "IN_TRANSIT": ["DELIVERED", "FAILED"],
    "DELIVERED":  [],
    "FAILED":     ["REASSIGNED"],
    "REASSIGNED": ["ASSIGNED"],
}


# ─── Delivery Zone ────────────────────────────────────────────────────────────

class DeliveryZone(BaseModel):
    """
    Geographic zone config. Determines delivery fee for an order's delivery address.
    Simple city-level zones for Zimbabwe deployment.
    """

    name          = models.CharField(max_length=100, unique=True)
    city          = models.CharField(max_length=100, db_index=True)
    province      = models.CharField(max_length=100, db_index=True)
    base_fee      = models.DecimalField(
        max_digits=6, decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
        default=Decimal("2.00"),
    )
    per_km_fee    = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.50"))
    max_fee       = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("15.00"))
    min_order_for_free_delivery = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    estimated_minutes = models.PositiveIntegerField(default=45)
    is_active     = models.BooleanField(default=True, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "logistics_zone"
        ordering = ["city", "name"]

    def __str__(self):
        return f"{self.name} — ${self.base_fee} base"

    def calculate_fee(self, distance_km: float = 0, order_total: Decimal = Decimal("0")) -> Decimal:
        """Calculate delivery fee for a given distance and order total."""
        if self.min_order_for_free_delivery and order_total >= self.min_order_for_free_delivery:
            return Decimal("0")
        fee = self.base_fee + Decimal(str(distance_km)) * self.per_km_fee
        return min(fee, self.max_fee).quantize(Decimal("0.01"))


# ─── Delivery ─────────────────────────────────────────────────────────────────

class Delivery(BaseModel):
    """
    Delivery record — one per order (created when order is ACCEPTED).
    Tracks driver assignment, GPS coordinates, and the full delivery lifecycle.
    """

    order         = models.OneToOneField(
        "orders.Order", on_delete=models.CASCADE, related_name="delivery"
    )
    driver        = models.ForeignKey(
        "drivers.DriverProfile",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="deliveries",
        db_index=True,
    )
    zone          = models.ForeignKey(
        DeliveryZone, on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    status        = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
        db_index=True,
    )

    # Pickup location (farmer's address)
    pickup_address     = models.TextField(blank=True, default="")
    pickup_latitude    = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    pickup_longitude   = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Dropoff location (customer's address — mirrors order.delivery_address)
    dropoff_address    = models.TextField(blank=True, default="")
    dropoff_latitude   = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    dropoff_longitude  = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Fee
    delivery_fee       = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("2.00"))
    driver_fee         = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("1.50"))

    # Distance / time
    distance_km        = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    estimated_minutes  = models.PositiveIntegerField(null=True, blank=True)

    # Tracking
    tracking_notes     = models.TextField(blank=True, default="")
    proof_of_delivery  = models.ImageField(upload_to="deliveries/proof/", null=True, blank=True)

    # Timestamps
    assigned_at        = models.DateTimeField(null=True, blank=True)
    accepted_at        = models.DateTimeField(null=True, blank=True)
    picked_up_at       = models.DateTimeField(null=True, blank=True)
    in_transit_at      = models.DateTimeField(null=True, blank=True)
    delivered_at       = models.DateTimeField(null=True, blank=True)
    failed_at          = models.DateTimeField(null=True, blank=True)
    failure_reason     = models.TextField(blank=True, default="")

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "logistics_delivery"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["driver", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"Delivery for Order {self.order.reference} [{self.status}]"

    def can_transition_to(self, new_status: str) -> tuple[bool, str]:
        allowed = DELIVERY_TRANSITIONS.get(self.status, [])
        if new_status in allowed:
            return True, ""
        return False, (
            f"Cannot move delivery from '{self.status}' to '{new_status}'. "
            f"Allowed: {allowed or ['none — terminal state']}."
        )


# ─── Delivery Event Log ───────────────────────────────────────────────────────

class DeliveryEvent(models.Model):
    """Immutable event log for every delivery status transition."""

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery    = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status   = models.CharField(max_length=20, choices=DeliveryStatus.choices)
    note        = models.TextField(blank=True, default="")
    latitude    = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude   = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL, null=True, blank=True,
    )
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "logistics_delivery_event"
        ordering = ["created_at"]

    def __str__(self):
        return f"DeliveryEvent: {self.from_status} → {self.to_status}"
