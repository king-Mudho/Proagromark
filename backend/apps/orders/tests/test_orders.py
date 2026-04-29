"""
apps/orders/tests/test_orders.py
Full test coverage: cart CRUD, checkout, state machine, tenant isolation, cancellation.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from decimal import Decimal
from unittest.mock import patch


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def approved_farmer(farmer_user, db):
    from apps.farmers.models import FarmerProfile
    p, _ = FarmerProfile.objects.get_or_create(user=farmer_user, defaults={"farm_name": "Test Farm"})
    p.kyc_status = "APPROVED"; p.is_accepting_orders = True; p.save()
    return p


@pytest.fixture
def product(approved_farmer, db):
    from apps.products.models import Product, ProductCategory
    cat = ProductCategory.objects.create(name="Veg2", slug="veg2")
    return Product.objects.create(
        farmer=approved_farmer, category=cat, name="Carrots",
        price=Decimal("3.00"), unit="KG", stock_quantity=100, status="ACTIVE",
    )


@pytest.fixture
def customer_address(customer_user, db):
    from apps.accounts.models import UserAddress
    return UserAddress.objects.create(
        user=customer_user, label="Home",
        line1="5 Main St", city="Harare",
        province="Harare", country="Zimbabwe",
        is_default=True,
    )


# ─── Cart ─────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCart:

    def test_get_empty_cart(self, customer_client):
        resp = customer_client.get(reverse("cart"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["item_count"] == 0

    def test_add_item_to_cart(self, customer_client, product):
        resp = customer_client.post(reverse("cart"), {
            "product_id": str(product.id),
            "quantity": 3,
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["item_count"] == 1
        assert resp.data["data"]["items"][0]["quantity"] == 3

    def test_add_same_item_increments_quantity(self, customer_client, product):
        customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 2}, format="json")
        customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 3}, format="json")
        resp = customer_client.get(reverse("cart"))
        assert resp.data["data"]["items"][0]["quantity"] == 5

    def test_add_item_exceeds_stock_rejected(self, customer_client, product):
        resp = customer_client.post(reverse("cart"), {
            "product_id": str(product.id),
            "quantity": 9999,
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_remove_item_from_cart(self, customer_client, product):
        add_resp = customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 2}, format="json")
        item_id  = add_resp.data["data"]["items"][0]["id"]
        del_resp = customer_client.delete(reverse("cart-item", kwargs={"item_id": item_id}))
        assert del_resp.status_code == status.HTTP_200_OK
        assert del_resp.data["data"]["item_count"] == 0

    def test_update_item_quantity(self, customer_client, product):
        add_resp = customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 2}, format="json")
        item_id  = add_resp.data["data"]["items"][0]["id"]
        upd_resp = customer_client.patch(
            reverse("cart-item", kwargs={"item_id": item_id}),
            {"quantity": 7}, format="json",
        )
        assert upd_resp.status_code == status.HTTP_200_OK
        assert upd_resp.data["data"]["items"][0]["quantity"] == 7

    def test_clear_cart(self, customer_client, product):
        customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 2}, format="json")
        del_resp = customer_client.delete(reverse("cart"))
        assert del_resp.status_code == status.HTTP_204_NO_CONTENT

    def test_farmer_cannot_use_cart(self, farmer_client, product):
        resp = farmer_client.get(reverse("cart"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_cannot_mix_farmers_in_cart(self, customer_client, product, db):
        from django.contrib.auth import get_user_model
        from apps.farmers.models import FarmerProfile
        from apps.products.models import Product, ProductCategory
        User = get_user_model()

        other_user   = User.objects.create_user(email="other2@farm.com", phone="+263779000002", first_name="O", last_name="F", role="FARMER")
        other_farmer = FarmerProfile.objects.create(user=other_user, kyc_status="APPROVED")
        cat          = ProductCategory.objects.create(name="Other", slug="other2")
        other_product = Product.objects.create(
            farmer=other_farmer, category=cat, name="Maize",
            price="2.00", unit="KG", stock_quantity=50, status="ACTIVE",
        )

        customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 1}, format="json")
        resp = customer_client.post(reverse("cart"), {"product_id": str(other_product.id), "quantity": 1}, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Checkout ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCheckout:

    def _add_to_cart(self, client, product, qty=2):
        return client.post(reverse("cart"), {"product_id": str(product.id), "quantity": qty}, format="json")

    def test_checkout_success(self, customer_client, product, customer_address):
        self._add_to_cart(customer_client, product, qty=2)
        with patch("apps.notifications.tasks.notify_farmer_new_order.delay"):
            resp = customer_client.post(reverse("checkout"), {
                "delivery_address_id": str(customer_address.id),
                "delivery_notes": "Leave at gate",
            }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        data = resp.data["data"]
        assert data["status"] == "PENDING"
        assert data["reference"].startswith("ORD-")
        assert len(data["items"]) == 1
        assert Decimal(data["gross_amount"]) == Decimal("6.00")  # 2 * 3.00

    def test_checkout_clears_cart(self, customer_client, product, customer_address):
        self._add_to_cart(customer_client, product, qty=1)
        with patch("apps.notifications.tasks.notify_farmer_new_order.delay"):
            customer_client.post(reverse("checkout"), {
                "delivery_address_id": str(customer_address.id),
            }, format="json")
        cart_resp = customer_client.get(reverse("cart"))
        assert cart_resp.data["data"]["item_count"] == 0

    def test_checkout_reserves_inventory(self, customer_client, product, customer_address):
        self._add_to_cart(customer_client, product, qty=5)
        with patch("apps.notifications.tasks.notify_farmer_new_order.delay"):
            customer_client.post(reverse("checkout"), {
                "delivery_address_id": str(customer_address.id),
            }, format="json")
        product.refresh_from_db()
        assert product.stock_quantity == 95  # 100 - 5

    def test_checkout_empty_cart_fails(self, customer_client, customer_address):
        resp = customer_client.post(reverse("checkout"), {
            "delivery_address_id": str(customer_address.id),
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_checkout_invalid_address_fails(self, customer_client, product):
        self._add_to_cart(customer_client, product)
        resp = customer_client.post(reverse("checkout"), {
            "delivery_address_id": "00000000-0000-0000-0000-000000000000",
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── State Machine ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestOrderStateMachine:

    @pytest.fixture
    def placed_order(self, customer_client, product, customer_address, db):
        customer_client.post(reverse("cart"), {"product_id": str(product.id), "quantity": 1}, format="json")
        with patch("apps.notifications.tasks.notify_farmer_new_order.delay"):
            resp = customer_client.post(reverse("checkout"), {
                "delivery_address_id": str(customer_address.id),
            }, format="json")
        from apps.orders.models import Order
        return Order.objects.get(id=resp.data["data"]["id"])

    def test_farmer_can_accept_pending_order(self, farmer_client, placed_order, approved_farmer):
        placed_order.farmer = approved_farmer
        placed_order.save()
        with patch("apps.notifications.tasks.notify_order_status_change.delay"):
            resp = farmer_client.post(
                reverse("farmer-order-status", kwargs={"order_id": placed_order.id}),
                {"status": "ACCEPTED", "note": "Will prepare today"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        placed_order.refresh_from_db()
        assert placed_order.status == "ACCEPTED"

    def test_farmer_cannot_skip_states(self, farmer_client, placed_order, approved_farmer):
        placed_order.farmer = approved_farmer
        placed_order.save()
        with patch("apps.notifications.tasks.notify_order_status_change.delay"):
            resp = farmer_client.post(
                reverse("farmer-order-status", kwargs={"order_id": placed_order.id}),
                {"status": "DELIVERED"},  # cannot skip ACCEPTED, PROCESSING, etc.
                format="json",
            )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_customer_can_cancel_pending_order(self, customer_client, placed_order):
        with patch("apps.notifications.tasks.notify_order_status_change.delay"):
            resp = customer_client.post(
                reverse("customer-order-cancel", kwargs={"order_id": placed_order.id}),
                {"cancellation_reason": "Changed my mind"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        placed_order.refresh_from_db()
        assert placed_order.status == "CANCELLED"

    def test_cancellation_releases_inventory(self, customer_client, product, placed_order):
        stock_before = product.stock_quantity
        with patch("apps.notifications.tasks.notify_order_status_change.delay"):
            customer_client.post(
                reverse("customer-order-cancel", kwargs={"order_id": placed_order.id}),
                {"cancellation_reason": "Test"},
                format="json",
            )
        product.refresh_from_db()
        assert product.stock_quantity == stock_before  # restored

    def test_customer_cannot_cancel_accepted_order(self, customer_client, placed_order):
        from apps.orders.models import OrderStatus
        placed_order.status = OrderStatus.ACCEPTED
        placed_order.save()
        resp = customer_client.post(
            reverse("customer-order-cancel", kwargs={"order_id": placed_order.id}),
            {"cancellation_reason": "Too late"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_terminal_state_cannot_transition(self, placed_order, approved_farmer, farmer_client):
        placed_order.farmer = approved_farmer
        placed_order.status = "DELIVERED"
        placed_order.save()
        resp = farmer_client.post(
            reverse("farmer-order-status", kwargs={"order_id": placed_order.id}),
            {"status": "CANCELLED"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_status_event_created_on_transition(self, farmer_client, placed_order, approved_farmer):
        placed_order.farmer = approved_farmer
        placed_order.save()
        with patch("apps.notifications.tasks.notify_order_status_change.delay"):
            farmer_client.post(
                reverse("farmer-order-status", kwargs={"order_id": placed_order.id}),
                {"status": "ACCEPTED"},
                format="json",
            )
        from apps.orders.models import OrderStatusEvent
        events = OrderStatusEvent.objects.filter(order=placed_order)
        assert events.count() == 2  # initial PENDING + ACCEPTED
        assert events.last().to_status == "ACCEPTED"
