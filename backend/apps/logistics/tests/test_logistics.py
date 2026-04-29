"""
apps/logistics/tests/test_logistics.py
Full test coverage: delivery creation, driver assignment, state machine,
location updates, earnings, tenant isolation.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from decimal import Decimal
from unittest.mock import patch


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def driver_profile(driver_user, db):
    from apps.drivers.models import DriverProfile
    p, _ = DriverProfile.objects.get_or_create(
        user=driver_user,
        defaults={
            "vehicle_type":         "MOTORCYCLE",
            "vehicle_registration": "ABC 1234",
            "is_available":         True,
            "is_online":            True,
            "is_verified":          True,
        },
    )
    return p


@pytest.fixture
def approved_farmer(farmer_user, db):
    from apps.farmers.models import FarmerProfile
    p, _ = FarmerProfile.objects.get_or_create(user=farmer_user, defaults={"farm_name": "Log Farm"})
    p.kyc_status = "APPROVED"; p.save()
    return p


@pytest.fixture
def delivered_order(customer_user, approved_farmer, db):
    from apps.accounts.models import UserAddress
    from apps.orders.models import Order

    addr = UserAddress.objects.create(
        user=customer_user, label="Home",
        line1="10 Log St", city="Harare",
        province="Harare", country="Zimbabwe", is_default=True,
    )
    return Order.objects.create(
        reference="ORD-LOG-001",
        customer=customer_user,
        farmer=approved_farmer,
        delivery_address=addr,
        gross_amount=Decimal("20.00"),
        delivery_fee=Decimal("2.00"),
        total_amount=Decimal("22.00"),
        commission_percent=Decimal("10"),
        commission_amount=Decimal("2.00"),
        net_amount=Decimal("18.00"),
        status="ACCEPTED",
    )


@pytest.fixture
def pending_delivery(delivered_order, db):
    from apps.logistics.services import DeliveryService
    return DeliveryService.create_for_order(delivered_order)


# ─── Driver Profile ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDriverProfile:

    def test_get_driver_profile(self, driver_client, driver_profile):
        resp = driver_client.get(reverse("driver-profile"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["vehicle_type"] == "MOTORCYCLE"

    def test_update_driver_profile(self, driver_client, driver_profile):
        resp = driver_client.patch(reverse("driver-profile"), {
            "vehicle_registration": "ZW 9999",
            "vehicle_color":        "Red",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        driver_profile.refresh_from_db()
        assert driver_profile.vehicle_registration == "ZW 9999"

    def test_customer_cannot_access_driver_profile(self, customer_client):
        resp = customer_client.get(reverse("driver-profile"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ─── Availability ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDriverAvailability:

    def test_go_offline(self, driver_client, driver_profile):
        resp = driver_client.post(reverse("driver-availability"), {
            "is_available": False,
            "is_online":    False,
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        driver_profile.refresh_from_db()
        assert driver_profile.is_available is False
        assert driver_profile.is_online is False

    def test_go_available(self, driver_client, driver_profile):
        driver_profile.is_available = False; driver_profile.save()
        resp = driver_client.post(reverse("driver-availability"), {"is_available": True}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        driver_profile.refresh_from_db()
        assert driver_profile.is_available is True


# ─── Location Update ──────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDriverLocation:

    def test_update_location(self, driver_client, driver_profile):
        resp = driver_client.post(reverse("driver-location"), {
            "latitude":  "-17.825166",
            "longitude": "31.033510",
            "accuracy":  10.5,
            "speed_kmh": 25.0,
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        driver_profile.refresh_from_db()
        assert driver_profile.current_latitude is not None

    def test_invalid_latitude_rejected(self, driver_client, driver_profile):
        resp = driver_client.post(reverse("driver-location"), {
            "latitude":  "999.0",  # invalid
            "longitude": "31.0",
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Delivery Assignment ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDeliveryAssignment:

    def test_admin_can_assign_driver(self, admin_client, pending_delivery, driver_profile):
        with patch("apps.notifications.tasks.notify_driver_new_delivery.delay"):
            resp = admin_client.post(
                reverse("logistics-assign", kwargs={"delivery_id": pending_delivery.id}),
                {"driver_id": str(driver_profile.id)},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["status"] == "ASSIGNED"
        assert resp.data["data"]["driver"]["id"] == str(driver_profile.id)

    def test_cannot_assign_unavailable_driver(self, admin_client, pending_delivery, driver_profile):
        driver_profile.is_available = False; driver_profile.save()
        with patch("apps.notifications.tasks.notify_driver_new_delivery.delay"):
            resp = admin_client.post(
                reverse("logistics-assign", kwargs={"delivery_id": pending_delivery.id}),
                {"driver_id": str(driver_profile.id)},
                format="json",
            )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_non_admin_cannot_assign(self, customer_client, pending_delivery, driver_profile):
        resp = customer_client.post(
            reverse("logistics-assign", kwargs={"delivery_id": pending_delivery.id}),
            {"driver_id": str(driver_profile.id)},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ─── Delivery State Machine ───────────────────────────────────────────────────

@pytest.mark.django_db
class TestDeliveryStateMachine:

    @pytest.fixture
    def assigned_delivery(self, admin_client, pending_delivery, driver_profile, db):
        with patch("apps.notifications.tasks.notify_driver_new_delivery.delay"):
            admin_client.post(
                reverse("logistics-assign", kwargs={"delivery_id": pending_delivery.id}),
                {"driver_id": str(driver_profile.id)},
                format="json",
            )
        pending_delivery.refresh_from_db()
        return pending_delivery

    def test_driver_accepts_delivery(self, driver_client, assigned_delivery, driver_profile):
        assigned_delivery.driver = driver_profile; assigned_delivery.save()
        with patch("apps.notifications.tasks.notify_delivery_status_change.delay"):
            resp = driver_client.post(
                reverse("driver-delivery-status", kwargs={"delivery_id": assigned_delivery.id}),
                {"status": "ACCEPTED"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        assigned_delivery.refresh_from_db()
        assert assigned_delivery.status == "ACCEPTED"

    def test_full_delivery_flow(self, driver_client, assigned_delivery, driver_profile):
        assigned_delivery.driver = driver_profile; assigned_delivery.save()
        statuses = ["ACCEPTED", "PICKED_UP", "IN_TRANSIT"]
        for s in statuses:
            with patch("apps.notifications.tasks.notify_delivery_status_change.delay"):
                with patch("apps.orders.services.OrderService.transition_status"):
                    resp = driver_client.post(
                        reverse("driver-delivery-status", kwargs={"delivery_id": assigned_delivery.id}),
                        {"status": s},
                        format="json",
                    )
            assert resp.status_code == status.HTTP_200_OK

        # Deliver
        with patch("apps.notifications.tasks.notify_delivery_status_change.delay"):
            with patch("apps.orders.services.OrderService.transition_status"):
                resp = driver_client.post(
                    reverse("driver-delivery-status", kwargs={"delivery_id": assigned_delivery.id}),
                    {"status": "DELIVERED"},
                    format="json",
                )
        assert resp.status_code == status.HTTP_200_OK
        assigned_delivery.refresh_from_db()
        assert assigned_delivery.status == "DELIVERED"

    def test_cannot_skip_states(self, driver_client, assigned_delivery, driver_profile):
        assigned_delivery.driver = driver_profile
        assigned_delivery.status = "ASSIGNED"; assigned_delivery.save()
        resp = driver_client.post(
            reverse("driver-delivery-status", kwargs={"delivery_id": assigned_delivery.id}),
            {"status": "DELIVERED"},  # skip ACCEPTED, PICKED_UP, IN_TRANSIT
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_failed_delivery_requires_reason(self, driver_client, assigned_delivery, driver_profile):
        assigned_delivery.driver = driver_profile
        assigned_delivery.status = "IN_TRANSIT"; assigned_delivery.save()
        resp = driver_client.post(
            reverse("driver-delivery-status", kwargs={"delivery_id": assigned_delivery.id}),
            {"status": "FAILED"},  # no failure_reason
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_driver_cannot_update_other_drivers_delivery(self, driver_client, pending_delivery):
        # pending_delivery has no driver assigned
        resp = driver_client.post(
            reverse("driver-delivery-status", kwargs={"delivery_id": pending_delivery.id}),
            {"status": "ACCEPTED"},
            format="json",
        )
        assert resp.status_code in (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND)


# ─── Earnings ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDriverEarnings:

    def test_get_earnings_summary(self, driver_client, driver_profile):
        resp = driver_client.get(reverse("driver-earnings-summary"))
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data["data"]
        assert "total_earnings" in data
        assert "pending_payout" in data
        assert "this_month_earnings" in data
