"""
apps/logistics/services.py
All logistics business logic.
Handles: delivery creation, driver assignment, state transitions,
         earnings calculation, location updates, and tracking.
"""

import logging
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ResourceNotFound, PermissionDeniedError
from apps.drivers.models import DriverProfile, DriverLocation, DriverEarning
from .models import Delivery, DeliveryEvent, DeliveryStatus, DeliveryZone, DELIVERY_TRANSITIONS

logger = logging.getLogger("apps.logistics")

# Default driver fee (percentage of delivery_fee)
DRIVER_FEE_PERCENT = Decimal("75")  # driver gets 75% of delivery fee


class DeliveryService:

    # ── Create delivery on order acceptance ───────────────────────────────────

    @staticmethod
    @transaction.atomic
    def create_for_order(order) -> Delivery:
        """
        Creates a Delivery record when an order moves to ACCEPTED.
        Called automatically via signals.
        """
        if hasattr(order, "delivery"):
            return order.delivery  # idempotent

        # Resolve address strings
        addr = order.delivery_address
        dropoff_str = f"{addr.line1}, {addr.city}" if addr else ""
        farmer      = order.farmer
        pickup_str  = farmer.farm_location or f"{farmer.display_name}'s Farm"

        delivery_fee = order.delivery_fee
        driver_fee   = (delivery_fee * DRIVER_FEE_PERCENT / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        delivery = Delivery.objects.create(
            order=order,
            status=DeliveryStatus.PENDING,
            pickup_address=pickup_str,
            dropoff_address=dropoff_str,
            dropoff_latitude=addr.latitude  if addr else None,
            dropoff_longitude=addr.longitude if addr else None,
            delivery_fee=delivery_fee,
            driver_fee=driver_fee,
        )

        DeliveryEvent.objects.create(
            delivery=delivery,
            from_status="",
            to_status=DeliveryStatus.PENDING,
            note="Delivery created — awaiting driver assignment.",
        )

        logger.info("Delivery created for order %s", order.reference)
        return delivery

    # ── Assign driver ─────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def assign_driver(
        delivery: Delivery,
        driver: DriverProfile,
        admin_user,
        delivery_fee: Decimal = None,
        driver_fee: Decimal = None,
    ) -> Delivery:
        """Admin assigns a driver to a pending (or re-assignment) delivery."""
        can, reason = delivery.can_transition_to("ASSIGNED")
        if not can:
            raise BusinessRuleViolation(reason)

        if not driver.is_available:
            raise BusinessRuleViolation(
                f"Driver {driver.display_name} is not currently available."
            )

        if driver.is_online is False:
            raise BusinessRuleViolation(
                f"Driver {driver.display_name} is offline."
            )

        old_status = delivery.status
        delivery.driver     = driver
        delivery.status     = DeliveryStatus.ASSIGNED
        delivery.assigned_at = timezone.now()
        if delivery_fee is not None:
            delivery.delivery_fee = delivery_fee
        if driver_fee is not None:
            delivery.driver_fee = driver_fee
        delivery.save()

        DeliveryEvent.objects.create(
            delivery=delivery,
            from_status=old_status,
            to_status=DeliveryStatus.ASSIGNED,
            note=f"Assigned to {driver.display_name} by admin.",
            created_by=admin_user,
        )

        # Notify driver
        from apps.notifications.tasks import notify_driver_new_delivery
        notify_driver_new_delivery.delay(
            driver_id=str(driver.id),
            delivery_id=str(delivery.id),
            order_reference=delivery.order.reference,
        )

        logger.info(
            "Delivery %s assigned to driver %s by %s",
            delivery.id, driver.id, admin_user.id,
        )
        return delivery

    # ── Driver status update ──────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def update_status(
        delivery: Delivery,
        new_status: str,
        driver,
        note: str = "",
        latitude=None,
        longitude=None,
        failure_reason: str = "",
    ) -> Delivery:
        """Driver updates their own delivery status."""
        # Verify the driver owns this delivery
        if delivery.driver_id != driver.id:
            raise PermissionDeniedError("You are not assigned to this delivery.")

        can, reason = delivery.can_transition_to(new_status)
        if not can:
            raise BusinessRuleViolation(reason)

        old_status   = delivery.status
        delivery.status = new_status
        now = timezone.now()

        if new_status == DeliveryStatus.ACCEPTED:
            delivery.accepted_at = now
        elif new_status == DeliveryStatus.PICKED_UP:
            delivery.picked_up_at = now
        elif new_status == DeliveryStatus.IN_TRANSIT:
            delivery.in_transit_at = now
        elif new_status == DeliveryStatus.DELIVERED:
            delivery.delivered_at = now
            DeliveryService._complete_delivery(delivery, driver)
        elif new_status == DeliveryStatus.FAILED:
            delivery.failed_at     = now
            delivery.failure_reason = failure_reason
            DeliveryService._fail_delivery(delivery)

        delivery.save()

        DeliveryEvent.objects.create(
            delivery=delivery,
            from_status=old_status,
            to_status=new_status,
            note=note,
            latitude=latitude,
            longitude=longitude,
            created_by=driver.user,
        )

        # Sync order status with delivery
        DeliveryService._sync_order_status(delivery, new_status, driver)

        # Notify relevant parties
        from apps.notifications.tasks import notify_delivery_status_change
        notify_delivery_status_change.delay(
            delivery_id=str(delivery.id),
            new_status=new_status,
        )

        return delivery

    @staticmethod
    def _complete_delivery(delivery: Delivery, driver: DriverProfile) -> None:
        """Create earning record when delivery is completed."""
        DriverEarning.objects.get_or_create(
            delivery=delivery,
            defaults={
                "driver":       driver,
                "gross_fee":    delivery.driver_fee,
                "platform_cut": (delivery.delivery_fee - delivery.driver_fee),
                "net_earning":  delivery.driver_fee,
            },
        )
        # Update driver stats
        DriverProfile.all_objects.filter(pk=driver.pk).update(
            total_deliveries=F("total_deliveries") + 1,
            total_earnings=F("total_earnings") + delivery.driver_fee,
        )

    @staticmethod
    def _fail_delivery(delivery: Delivery) -> None:
        """Mark driver available again after a failed delivery."""
        if delivery.driver:
            DriverProfile.all_objects.filter(pk=delivery.driver_id).update(is_available=True)

    @staticmethod
    def _sync_order_status(delivery: Delivery, delivery_status: str, driver) -> None:
        """Keep order status in sync with delivery milestones."""
        from apps.orders.services import OrderService

        order_status_map = {
            DeliveryStatus.ACCEPTED:   None,          # already ACCEPTED from payment
            DeliveryStatus.PICKED_UP:  None,
            DeliveryStatus.IN_TRANSIT: "DISPATCHED",
            DeliveryStatus.DELIVERED:  "DELIVERED",
        }

        target_order_status = order_status_map.get(delivery_status)
        if target_order_status:
            try:
                OrderService.transition_status(
                    order=delivery.order,
                    new_status=target_order_status,
                    user=driver.user,
                    note=f"Automatically updated from delivery status: {delivery_status}",
                )
            except Exception as e:
                logger.warning("Could not sync order status for delivery %s: %s", delivery.id, e)

    # ── Reassign driver ───────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def reassign_driver(delivery: Delivery, new_driver: DriverProfile, admin_user) -> Delivery:
        can, reason = delivery.can_transition_to("REASSIGNED")
        if not can:
            raise BusinessRuleViolation(reason)

        old_driver = delivery.driver

        # First move to REASSIGNED
        delivery.status = "REASSIGNED"
        delivery.save(update_fields=["status", "updated_at"])

        DeliveryEvent.objects.create(
            delivery=delivery,
            from_status=delivery.status,
            to_status="REASSIGNED",
            note=f"Reassigned from {old_driver.display_name if old_driver else 'unassigned'} to {new_driver.display_name}.",
            created_by=admin_user,
        )

        # Then assign to new driver
        return DeliveryService.assign_driver(delivery, new_driver, admin_user)

    # ── Location update ───────────────────────────────────────────────────────

    @staticmethod
    def update_driver_location(
        driver: DriverProfile,
        latitude, longitude,
        accuracy=None, speed_kmh=None,
        delivery_id: str = None,
    ) -> None:
        """Update driver's current position and log it."""
        from django.utils import timezone

        driver.current_latitude    = latitude
        driver.current_longitude   = longitude
        driver.last_location_update = timezone.now()
        driver.save(update_fields=["current_latitude", "current_longitude", "last_location_update"])

        delivery = None
        if delivery_id:
            try:
                delivery = Delivery.objects.get(id=delivery_id, driver=driver)
            except Delivery.DoesNotExist:
                pass

        DriverLocation.objects.create(
            driver=driver,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            speed_kmh=speed_kmh,
            delivery=delivery,
        )

    # ── Fetch helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def get_driver_delivery(delivery_id: str, driver: DriverProfile) -> Delivery:
        try:
            return Delivery.objects.select_related(
                "order__customer", "order__farmer__user",
                "order__delivery_address", "driver__user",
                "zone",
            ).prefetch_related("events__created_by").get(
                id=delivery_id, driver=driver
            )
        except Delivery.DoesNotExist:
            raise ResourceNotFound("Delivery", delivery_id)

    @staticmethod
    def list_driver_deliveries(driver: DriverProfile, status: str = None):
        qs = Delivery.objects.filter(driver=driver).select_related(
            "order__customer", "order__farmer",
        ).order_by("-created_at")
        if status:
            qs = qs.filter(status=status)
        return qs

    @staticmethod
    def list_all_deliveries(filters: dict = None):
        """Admin: list all deliveries with optional filters."""
        qs = Delivery.all_objects.select_related(
            "order__customer", "order__farmer__user",
            "driver__user", "zone",
        ).order_by("-created_at")
        if filters:
            if filters.get("status"):
                qs = qs.filter(status=filters["status"])
            if filters.get("driver_id"):
                qs = qs.filter(driver_id=filters["driver_id"])
            if filters.get("unassigned"):
                qs = qs.filter(driver__isnull=True)
        return qs

    @staticmethod
    def list_available_drivers(zone_city: str = None):
        """Returns drivers who are online and available."""
        qs = DriverProfile.objects.filter(
            is_available=True, is_online=True, is_verified=True, is_active=True
        ).select_related("user")
        if zone_city:
            # Future: filter by proximity
            pass
        return qs
