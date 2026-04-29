"""
apps/drivers/models.py

Driver profile system:
  - DriverProfile   — extends User with vehicle info, availability, earnings
  - DriverLocation  — real-time GPS snapshot per driver
  - DriverEarning   — per-delivery earnings record
  - DriverRating    — per-delivery customer rating for driver
"""

import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.core.models import BaseModel, ActiveManager


class VehicleType(models.TextChoices):
    MOTORCYCLE = "MOTORCYCLE", "Motorcycle"
    CAR        = "CAR",        "Car"
    PICKUP     = "PICKUP",     "Pickup Truck"
    VAN        = "VAN",        "Van"
    BICYCLE    = "BICYCLE",    "Bicycle"


class DriverProfile(BaseModel):
    """
    Extended profile for DRIVER role users.
    Auto-created by accounts.signals on DRIVER registration.
    """

    user                  = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="driver_profile",
    )

    # Vehicle
    vehicle_type          = models.CharField(
        max_length=20, choices=VehicleType.choices,
        default=VehicleType.MOTORCYCLE, db_index=True
    )
    vehicle_registration  = models.CharField(max_length=20, blank=True, default="")
    vehicle_color         = models.CharField(max_length=50, blank=True, default="")
    vehicle_make_model    = models.CharField(max_length=100, blank=True, default="")

    # Availability
    is_available          = models.BooleanField(default=False, db_index=True)
    is_online             = models.BooleanField(default=False, db_index=True)
    current_latitude      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_longitude     = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_location_update  = models.DateTimeField(null=True, blank=True)

    # Stats
    total_deliveries      = models.PositiveIntegerField(default=0)
    total_earnings        = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    rating                = models.DecimalField(
        max_digits=3, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    rating_count          = models.PositiveIntegerField(default=0)

    # Documents
    license_number        = models.CharField(max_length=50, blank=True, default="")
    license_document      = models.FileField(upload_to="drivers/licenses/", null=True, blank=True)
    is_verified           = models.BooleanField(default=False, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table     = "drivers_profile"
        verbose_name = "Driver Profile"

    def __str__(self):
        return f"Driver: {self.user.full_name} [{self.vehicle_type}]"

    @property
    def display_name(self) -> str:
        return self.user.full_name

    @property
    def has_location(self) -> bool:
        return self.current_latitude is not None and self.current_longitude is not None


class DriverLocation(models.Model):
    """
    Timestamped GPS snapshot.
    Written every ~10 seconds by the driver app while on a delivery.
    Used for real-time tracking UI.
    """
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    driver      = models.ForeignKey(
        DriverProfile, on_delete=models.CASCADE, related_name="location_history"
    )
    latitude    = models.DecimalField(max_digits=9, decimal_places=6)
    longitude   = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy    = models.FloatField(null=True, blank=True)
    speed_kmh   = models.FloatField(null=True, blank=True)
    delivery    = models.ForeignKey(
        "logistics.Delivery", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="location_pings",
    )
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "drivers_location"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["driver", "created_at"]),
            models.Index(fields=["delivery", "created_at"]),
        ]

    def __str__(self):
        return f"Location({self.driver.display_name}) at ({self.latitude}, {self.longitude})"


class DriverEarning(BaseModel):
    """Per-delivery earning record for a driver."""

    driver      = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, related_name="earnings")
    delivery    = models.OneToOneField(
        "logistics.Delivery", on_delete=models.CASCADE, related_name="earning"
    )
    gross_fee   = models.DecimalField(max_digits=8, decimal_places=2)
    platform_cut = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"))
    net_earning = models.DecimalField(max_digits=8, decimal_places=2)
    paid_out    = models.BooleanField(default=False, db_index=True)
    paid_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "drivers_earning"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Earning ${self.net_earning} — {self.driver.display_name}"


class DriverRating(BaseModel):
    """Customer rating for a driver after a delivery."""

    driver   = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, related_name="ratings")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="driver_ratings")
    delivery = models.OneToOneField(
        "logistics.Delivery", on_delete=models.CASCADE, related_name="driver_rating"
    )
    score    = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment  = models.TextField(blank=True, default="")

    class Meta:
        db_table = "drivers_rating"

    def __str__(self):
        return f"Rating {self.score}/5 for {self.driver.display_name}"
