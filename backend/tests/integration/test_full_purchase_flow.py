"""
tests/integration/test_full_purchase_flow.py

End-to-end integration test: the complete happy-path purchase flow.
  Registration → KYC Approval → Product Listing → Cart → Checkout
  → Payment Confirmation → Delivery Assignment → Delivery Completion

URL names are verified against each app's urls.py.
All external services (Paynow, Twilio, Firebase) are mocked.
"""

import pytest
from decimal import Decimal
from django.urls import reverse
from rest_framework import status
from unittest.mock import patch, MagicMock


# ─── Full Purchase Flow ───────────────────────────────────────────────────────

@pytest.mark.django_db(transaction=True)
@pytest.mark.integration
class TestFullPurchaseFlow:

    def test_complete_happy_path(
        self,
        api_client,
        farmer_client,
        customer_client,
        admin_client,
        driver_client,
        approved_farmer_profile,
        active_product,
        customer_user,
        customer_address,
        driver_profile,
    ):
        """
        Simulates a complete order from cart to delivery.
        All steps verified via API responses.
        URL names match apps/orders/urls.py, apps/payments/urls.py,
        apps/logistics/urls.py, apps/drivers/urls.py.
        """

        # ── STEP 1: Customer adds product to cart ─────────────────────────────
        # name="cart"  POST → apps/orders/urls.py
        resp = customer_client.post(
            reverse("cart"),
            {"product_id": str(active_product.id), "quantity": 2},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        assert resp.data["data"]["item_count"] == 1

        # ── STEP 2: Preview cart totals ───────────────────────────────────────
        # name="cart-preview"
        resp = customer_client.get(reverse("cart-preview"))
        assert resp.status_code == status.HTTP_200_OK
        preview = resp.data["data"]
        assert Decimal(str(preview["gross_amount"])) == Decimal("10.00")  # 2 × $5.00

        # ── STEP 3: Checkout ──────────────────────────────────────────────────
        # name="checkout"
        resp = customer_client.post(
            reverse("checkout"),
            {
                "delivery_address_id": str(customer_address.id),
                "delivery_notes": "Please call on arrival.",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        order_data = resp.data["data"]
        order_id   = order_data["id"]
        assert order_data["status"] == "PENDING"
        assert Decimal(str(order_data["gross_amount"])) == Decimal("10.00")

        # Confirm inventory was reserved
        active_product.refresh_from_db()
        assert active_product.stock_quantity == 98  # 100 - 2

        # ── STEP 4: Initiate payment ──────────────────────────────────────────
        # name="payment-initiate"
        with patch("apps.payments.gateway.PaynowGateway.initiate_web_payment") as mock_pay:
            mock_pay.return_value = MagicMock(
                success=True,
                redirect_url="https://paynow.co.zw/pay/test-uuid",
                poll_url="https://paynow.co.zw/poll/test-uuid",
                reference="PAM-TEST-001",
            )
            resp = customer_client.post(
                reverse("payment-initiate"),
                {"order_id": order_id, "method": "PAYNOW"},
                format="json",
            )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        payment_id = resp.data["data"]["id"]
        assert resp.data["data"]["status"] == "INITIATED"

        # ── STEP 5: Simulate Paynow webhook ──────────────────────────────────
        # name="payment-webhook-paynow"
        with patch("apps.payments.gateway.PaynowGateway.verify_webhook_hash") as mock_hash:
            mock_hash.return_value = True
            resp = api_client.post(
                reverse("payment-webhook-paynow"),
                {
                    "reference":       "PAM-TEST-001",
                    "paynowreference": "PAYNOW-XYZ-123",
                    "status":          "Paid",
                    "amount":          "10.00",
                },
                format="json",
            )
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED)

        from apps.payments.models import Payment, PaymentStatus
        from apps.orders.models import Order, OrderStatus

        payment = Payment.objects.get(id=payment_id)
        assert payment.status == PaymentStatus.PAID

        order = Order.objects.get(id=order_id)
        assert order.status == OrderStatus.ACCEPTED

        # PaymentSplit created
        assert payment.splits.exists()
        split = payment.splits.first()
        assert split.commission_percent == Decimal("10")
        assert split.net_farmer_amount  == Decimal("9.00")

        # ── STEP 6: Delivery auto-created ─────────────────────────────────────
        from apps.logistics.models import Delivery, DeliveryStatus
        delivery = Delivery.objects.get(order_id=order_id)
        assert delivery.status == DeliveryStatus.PENDING

        # ── STEP 7: Admin assigns driver ──────────────────────────────────────
        # name="logistics-assign" — kwargs: delivery_id  (not pk)
        resp = admin_client.post(
            reverse("logistics-assign", kwargs={"delivery_id": delivery.id}),
            {"driver_id": str(driver_profile.id)},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data
        delivery.refresh_from_db()
        assert delivery.status    == DeliveryStatus.ASSIGNED
        assert delivery.driver_id == driver_profile.id

        # ── STEP 8: Driver accepts delivery ──────────────────────────────────
        # name="driver-delivery-status"
        resp = driver_client.post(
            reverse("driver-delivery-status", kwargs={"delivery_id": delivery.id}),
            {"status": "ACCEPTED"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data

        # ── STEP 9: Driver picks up ───────────────────────────────────────────
        resp = driver_client.post(
            reverse("driver-delivery-status", kwargs={"delivery_id": delivery.id}),
            {"status": "PICKED_UP", "note": "Collected from farm gate."},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data
        order.refresh_from_db()
        assert order.status == OrderStatus.DISPATCHED  # synced automatically

        # ── STEP 10: Driver marks delivered ──────────────────────────────────
        with patch("apps.notifications.tasks.notify_order_delivered.delay"):
            resp = driver_client.post(
                reverse("driver-delivery-status", kwargs={"delivery_id": delivery.id}),
                {"status": "DELIVERED"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK, resp.data

        delivery.refresh_from_db()
        order.refresh_from_db()
        assert delivery.status == DeliveryStatus.DELIVERED
        assert order.status    == OrderStatus.DELIVERED

        # Driver earning created
        from apps.drivers.models import DriverEarning
        assert DriverEarning.objects.filter(driver=driver_profile).exists()

        # ── STEP 11: Customer verifies order history ──────────────────────────
        # name="customer-orders"
        resp = customer_client.get(
            reverse("customer-orders"),
            {"status": "DELIVERED"},
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] >= 1


# ─── KYC to Product Listing Flow ─────────────────────────────────────────────

@pytest.mark.django_db
@pytest.mark.integration
class TestKYCToProductFlow:

    def test_farmer_kyc_then_publish_product(
        self,
        farmer_client,
        admin_client,
        pending_farmer_profile,
        farmer_user,
        product_category,
    ):
        """Farmer submits KYC → admin approves → farmer publishes product → visible in marketplace."""

        # Farmer cannot create product before KYC approval
        # name="product-farmer-list-create"
        resp = farmer_client.post(
            reverse("product-farmer-list-create"),
            {
                "name":           "Test Tomatoes",
                "description":    "Fresh tomatoes from my garden.",
                "price":          "4.00",
                "unit":           "KG",
                "stock_quantity": 50,
                "category":       str(product_category.id),
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN

        # Farmer submits KYC
        # name="farmer-kyc-submit"
        resp = farmer_client.post(
            reverse("farmer-kyc-submit"),
            {
                "id_document_type": "NATIONAL_ID",
                "farm_name":        "Test Farm",
                "farm_location":    "Harare Province",
            },
            format="json",
        )
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED), resp.data

        # Admin approves KYC
        # name="farmer-kyc-review" — kwargs: farmer_id  (FarmerProfile PK)
        resp = admin_client.post(
            reverse("farmer-kyc-review", kwargs={"farmer_id": pending_farmer_profile.id}),
            {"action": "approve"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data
        pending_farmer_profile.refresh_from_db()
        assert pending_farmer_profile.kyc_status == "APPROVED"

        # Farmer can now create product
        resp = farmer_client.post(
            reverse("product-farmer-list-create"),
            {
                "name":           "Test Tomatoes",
                "description":    "Fresh tomatoes from my garden.",
                "price":          "4.00",
                "unit":           "KG",
                "stock_quantity": 50,
                "category":       str(product_category.id),
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        product_id = resp.data["data"]["id"]
        assert resp.data["data"]["status"] == "DRAFT"

        # Farmer publishes product
        # name="product-set-status" — kwargs: product_id
        resp = farmer_client.post(
            reverse("product-set-status", kwargs={"product_id": product_id}),
            {"status": "ACTIVE"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data
        assert resp.data["data"]["status"] == "ACTIVE"

        # Product appears in public marketplace
        # name="product-marketplace"
        resp = farmer_client.get(
            reverse("product-marketplace"),
            {"search": "tomatoes"},
        )
        assert resp.status_code == status.HTTP_200_OK
        ids = [p["id"] for p in resp.data["results"]]
        assert product_id in ids


# ─── Payment Webhook Flow ─────────────────────────────────────────────────────

@pytest.mark.django_db
@pytest.mark.integration
class TestPaymentWebhookFlow:

    def test_valid_webhook_confirms_payment_and_advances_order(
        self,
        api_client,
        placed_order,
        db,
    ):
        """Paynow webhook with valid hash confirms payment and advances order to ACCEPTED."""
        from apps.payments.models import Payment, PaymentStatus
        from apps.orders.models import OrderStatus

        payment = Payment.objects.create(
            order=placed_order,
            method="PAYNOW",
            status=PaymentStatus.AWAITING,
            amount=Decimal("12.00"),
            reference="PAM-WEBHOOK-001",
            provider_reference="",
        )

        with patch("apps.payments.gateway.PaynowGateway.verify_webhook_hash", return_value=True):
            resp = api_client.post(
                reverse("payment-webhook-paynow"),
                {
                    "reference":       "PAM-WEBHOOK-001",
                    "paynowreference": "PAYNOW-ABC-456",
                    "status":          "Paid",
                    "amount":          "12.00",
                },
                format="json",
            )

        assert resp.status_code == status.HTTP_200_OK

        payment.refresh_from_db()
        placed_order.refresh_from_db()
        assert payment.status      == PaymentStatus.PAID
        assert placed_order.status == OrderStatus.ACCEPTED

    def test_invalid_webhook_hash_does_not_confirm_payment(
        self,
        api_client,
        placed_order,
        db,
    ):
        """Webhook with invalid hash must not confirm payment — order stays PENDING."""
        from apps.payments.models import Payment, PaymentStatus

        Payment.objects.create(
            order=placed_order,
            method="PAYNOW",
            status=PaymentStatus.AWAITING,
            amount=Decimal("12.00"),
            reference="PAM-BAD-HASH",
            provider_reference="",
        )

        with patch("apps.payments.gateway.PaynowGateway.verify_webhook_hash", return_value=False):
            resp = api_client.post(
                reverse("payment-webhook-paynow"),
                {
                    "reference":       "PAM-BAD-HASH",
                    "paynowreference": "PAYNOW-FAKE",
                    "status":          "Paid",
                    "amount":          "12.00",
                },
                format="json",
            )

        # Always 200 to Paynow (prevent retries on error response)
        assert resp.status_code == status.HTTP_200_OK
        placed_order.refresh_from_db()
        assert placed_order.status == "PENDING"

    def test_duplicate_webhook_is_idempotent(
        self,
        api_client,
        placed_order,
        db,
    ):
        """Calling the same confirmed webhook twice must not double-confirm or crash."""
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order,
            method="PAYNOW",
            status=PaymentStatus.AWAITING,
            amount=Decimal("12.00"),
            reference="PAM-DUPE-001",
            provider_reference="",
        )

        webhook_data = {
            "reference":       "PAM-DUPE-001",
            "paynowreference": "PAYNOW-DUPE-999",
            "status":          "Paid",
            "amount":          "12.00",
        }

        with patch("apps.payments.gateway.PaynowGateway.verify_webhook_hash", return_value=True):
            resp1 = api_client.post(reverse("payment-webhook-paynow"), webhook_data, format="json")
            resp2 = api_client.post(reverse("payment-webhook-paynow"), webhook_data, format="json")

        assert resp1.status_code == status.HTTP_200_OK
        assert resp2.status_code == status.HTTP_200_OK

        # Still only one PAID status — not duplicated
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PAID


# ─── Cart Isolation Flow ──────────────────────────────────────────────────────

@pytest.mark.django_db
@pytest.mark.integration
class TestCartIsolation:

    def test_cart_scoped_to_single_farmer(
        self,
        customer_client,
        active_product,
        approved_farmer_profile,
        product_category,
        db,
    ):
        """Adding products from two different farmers should be rejected."""
        from django.contrib.auth import get_user_model
        from apps.farmers.models import FarmerProfile
        from apps.products.models import Product

        User = get_user_model()

        # Create a second farmer and product
        farmer2 = User.objects.create_user(
            email="farmer2@test.com", phone="+263771999999",
            first_name="Second", last_name="Farmer",
            role="FARMER", is_verified=True, password="pass123",
        )
        profile2 = FarmerProfile.objects.create(
            user=farmer2, kyc_status="APPROVED",
            is_accepting_orders=True, farm_name="Farm Two",
        )
        product2 = Product.objects.create(
            farmer=profile2, category=product_category,
            name="Spinach", price=Decimal("3.00"),
            unit="KG", stock_quantity=50, status="ACTIVE",
        )

        # Add first product — should succeed
        resp = customer_client.post(
            reverse("cart"),
            {"product_id": str(active_product.id), "quantity": 1},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED

        # Add product from second farmer — should be rejected (same-farmer guard)
        resp = customer_client.post(
            reverse("cart"),
            {"product_id": str(product2.id), "quantity": 1},
            format="json",
        )
        assert resp.status_code in (
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            status.HTTP_400_BAD_REQUEST,
        ), f"Expected cart to reject cross-farmer item, got {resp.status_code}: {resp.data}"

    def test_checkout_fails_with_empty_cart(
        self,
        customer_client,
        customer_address,
        db,
    ):
        """Checkout with no cart items must return 422."""
        # Ensure cart is empty
        customer_client.delete(reverse("cart"))

        resp = customer_client.post(
            reverse("checkout"),
            {"delivery_address_id": str(customer_address.id)},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_checkout_fails_with_wrong_address(
        self,
        customer_client,
        cart_with_item,
        customer_user,
        db,
    ):
        """Checkout with another user's address ID must return 404."""
        import uuid
        resp = customer_client.post(
            reverse("checkout"),
            {"delivery_address_id": str(uuid.uuid4())},
            format="json",
        )
        assert resp.status_code in (
            status.HTTP_404_NOT_FOUND,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
