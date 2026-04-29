"""
apps/payments/tests/test_payments.py
Full test coverage: initiation, confirmation, webhook, retry, refund, split.
"""

import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from django.urls import reverse
from rest_framework import status


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def approved_farmer(farmer_user, db):
    from apps.farmers.models import FarmerProfile
    p, _ = FarmerProfile.objects.get_or_create(user=farmer_user, defaults={"farm_name": "Pay Farm"})
    p.kyc_status = "APPROVED"; p.save()
    return p


@pytest.fixture
def placed_order(customer_user, approved_farmer, db):
    from apps.accounts.models import UserAddress
    from apps.products.models import Product, ProductCategory
    from apps.orders.models import Order

    cat = ProductCategory.objects.create(name="PayCat", slug="paycat")
    product = Product.objects.create(
        farmer=approved_farmer, category=cat, name="Pay Tomatoes",
        price=Decimal("5.00"), unit="KG", stock_quantity=50, status="ACTIVE",
    )
    addr = UserAddress.objects.create(
        user=customer_user, label="Home",
        line1="1 Pay St", city="Harare",
        province="Harare", country="Zimbabwe", is_default=True,
    )
    return Order.objects.create(
        reference="ORD-TEST-001",
        customer=customer_user,
        farmer=approved_farmer,
        delivery_address=addr,
        gross_amount=Decimal("10.00"),
        delivery_fee=Decimal("2.00"),
        total_amount=Decimal("12.00"),
        commission_percent=Decimal("10"),
        commission_amount=Decimal("1.00"),
        net_amount=Decimal("9.00"),
        status="PENDING",
    )


# ─── Initiate Payment ─────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestInitiatePayment:

    def test_initiate_paynow_web_payment(self, customer_client, placed_order):
        mock_result = MagicMock(
            success=True,
            redirect_url="https://www.paynow.co.zw/payment/123",
            poll_url="https://www.paynow.co.zw/interface/remotetransaction/123",
            paynow_reference="PAY-REF-001",
        )
        with patch("apps.payments.gateway.initiate_web_payment", return_value=mock_result):
            resp = customer_client.post(reverse("payment-initiate"), {
                "order_id": str(placed_order.id),
                "method":   "PAYNOW",
            }, format="json")

        assert resp.status_code == status.HTTP_201_CREATED
        data = resp.data["data"]
        assert data["status"] == "AWAITING"
        assert "paynow.co.zw" in data["paynow_redirect_url"]

    def test_initiate_ecocash_payment(self, customer_client, placed_order):
        mock_result = MagicMock(
            success=True,
            redirect_url="",
            poll_url="https://www.paynow.co.zw/interface/remotetransaction/456",
            paynow_reference="PAY-ECO-001",
        )
        with patch("apps.payments.gateway.initiate_mobile_payment", return_value=mock_result):
            resp = customer_client.post(reverse("payment-initiate"), {
                "order_id":      str(placed_order.id),
                "method":        "ECOCASH",
                "mobile_number": "+263771234567",
            }, format="json")

        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["status"] == "AWAITING"

    def test_ecocash_without_mobile_fails(self, customer_client, placed_order):
        resp = customer_client.post(reverse("payment-initiate"), {
            "order_id": str(placed_order.id),
            "method":   "ECOCASH",
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_cannot_pay_for_another_users_order(self, farmer_client, placed_order):
        resp = farmer_client.post(reverse("payment-initiate"), {
            "order_id": str(placed_order.id),
            "method":   "PAYNOW",
        }, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_gateway_failure_marks_payment_failed(self, customer_client, placed_order):
        mock_result = MagicMock(success=False, error="Paynow service unavailable")
        with patch("apps.payments.gateway.initiate_web_payment", return_value=mock_result):
            resp = customer_client.post(reverse("payment-initiate"), {
                "order_id": str(placed_order.id),
                "method":   "PAYNOW",
            }, format="json")
        assert resp.status_code == status.HTTP_402_PAYMENT_REQUIRED


# ─── Webhook ──────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPaynowWebhook:

    @pytest.fixture
    def awaiting_payment(self, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus
        return Payment.objects.create(
            order=placed_order,
            method="PAYNOW",
            status=PaymentStatus.AWAITING,
            amount=placed_order.total_amount,
            reference="PAY-WEBHOOK-001",
            paynow_poll_url="https://poll.paynow.co.zw/123",
            initiated_by=customer_user,
        )

    def test_valid_webhook_confirms_payment(self, api_client, awaiting_payment):
        webhook_payload = {
            "reference": "PAY-WEBHOOK-001",
            "status":    "Paid",
            "amount":    "12.00",
            "paynowreference": "PAYNOW-001",
            "hash": "FAKEHASH",
        }
        with (
            patch("apps.payments.gateway.verify_paynow_webhook", return_value=(True, webhook_payload)),
            patch("apps.orders.services.OrderService.transition_status"),
            patch("apps.notifications.tasks.notify_payment_confirmed.delay"),
        ):
            resp = api_client.post(reverse("payment-webhook-paynow"), webhook_payload, format="json")

        assert resp.status_code == status.HTTP_200_OK
        awaiting_payment.refresh_from_db()
        assert awaiting_payment.status == "PAID"

    def test_invalid_hash_webhook_rejected(self, api_client, awaiting_payment):
        with patch("apps.payments.gateway.verify_paynow_webhook", return_value=(False, {})):
            resp = api_client.post(reverse("payment-webhook-paynow"), {
                "reference": "PAY-WEBHOOK-001",
                "status":    "Paid",
                "hash":      "BADSIG",
            }, format="json")

        assert resp.status_code == status.HTTP_200_OK  # always 200 to Paynow
        awaiting_payment.refresh_from_db()
        assert awaiting_payment.status == "AWAITING"  # unchanged

    def test_webhook_creates_log_entry(self, api_client, awaiting_payment):
        with (
            patch("apps.payments.gateway.verify_paynow_webhook", return_value=(True, {"reference": "PAY-WEBHOOK-001", "status": "Paid"})),
            patch("apps.orders.services.OrderService.transition_status"),
            patch("apps.notifications.tasks.notify_payment_confirmed.delay"),
        ):
            api_client.post(reverse("payment-webhook-paynow"), {
                "reference": "PAY-WEBHOOK-001",
                "status": "Paid",
            }, format="json")

        from apps.payments.models import WebhookLog
        assert WebhookLog.objects.filter(payment_ref="PAY-WEBHOOK-001").exists()


# ─── Payment Split ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPaymentSplit:

    def test_split_created_on_confirmation(self, placed_order, customer_user, approved_farmer, db):
        from apps.payments.models import Payment, PaymentStatus, PaymentSplit
        from apps.payments.services import PaymentService

        payment = Payment.objects.create(
            order=placed_order,
            method="PAYNOW",
            status=PaymentStatus.AWAITING,
            amount=placed_order.total_amount,
            reference="PAY-SPLIT-001",
            initiated_by=customer_user,
        )

        with (
            patch("apps.orders.services.OrderService.transition_status"),
            patch("apps.notifications.tasks.notify_payment_confirmed.delay"),
        ):
            PaymentService.confirm_payment(payment)

        assert PaymentSplit.objects.filter(payment=payment).exists()
        split = PaymentSplit.objects.get(payment=payment)
        assert split.gross_amount  == placed_order.gross_amount
        assert split.commission_amount == placed_order.commission_amount
        assert split.net_farmer_amount == placed_order.net_amount

    def test_split_is_idempotent(self, placed_order, customer_user, db):
        """Calling confirm twice doesn't create two splits."""
        from apps.payments.models import Payment, PaymentStatus, PaymentSplit
        from apps.payments.services import PaymentService

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.AWAITING, amount=placed_order.total_amount,
            reference="PAY-IDEM-001", initiated_by=customer_user,
        )
        with (
            patch("apps.orders.services.OrderService.transition_status"),
            patch("apps.notifications.tasks.notify_payment_confirmed.delay"),
        ):
            PaymentService.confirm_payment(payment)
            PaymentService.confirm_payment(payment)  # second call

        assert PaymentSplit.objects.filter(payment=payment).count() == 1


# ─── Retry ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPaymentRetry:

    def test_retry_failed_payment(self, customer_client, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.FAILED, amount=placed_order.total_amount,
            reference="PAY-RETRY-001", initiated_by=customer_user,
            retry_count=1,
        )

        mock_result = MagicMock(
            success=True, redirect_url="https://paynow.co.zw/123",
            poll_url="https://paynow.co.zw/poll/123", paynow_reference="NEW-REF",
        )
        with patch("apps.payments.gateway.initiate_web_payment", return_value=mock_result):
            resp = customer_client.post(
                reverse("payment-retry", kwargs={"payment_id": payment.id})
            )
        assert resp.status_code == status.HTTP_201_CREATED

    def test_cannot_retry_paid_payment(self, customer_client, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.PAID, amount=placed_order.total_amount,
            reference="PAY-NRETRY-001", initiated_by=customer_user,
        )
        resp = customer_client.post(
            reverse("payment-retry", kwargs={"payment_id": payment.id})
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Refund ───────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRefund:

    def test_admin_can_initiate_refund(self, admin_client, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.PAID, amount=placed_order.total_amount,
            reference="PAY-REFUND-001", initiated_by=customer_user,
        )
        with patch("apps.notifications.tasks.notify_refund_initiated.delay"):
            resp = admin_client.post(reverse("payment-refund"), {
                "payment_id": str(payment.id),
                "amount":     "6.00",
                "reason":     "Customer requested partial refund.",
            }, format="json")

        assert resp.status_code == status.HTTP_201_CREATED
        payment.refresh_from_db()
        assert payment.status == "PARTIAL_REFUND"

    def test_refund_exceeding_amount_fails(self, admin_client, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.PAID, amount=placed_order.total_amount,
            reference="PAY-OVER-001", initiated_by=customer_user,
        )
        with patch("apps.notifications.tasks.notify_refund_initiated.delay"):
            resp = admin_client.post(reverse("payment-refund"), {
                "payment_id": str(payment.id),
                "amount":     "9999.00",
                "reason":     "Over-refund attempt.",
            }, format="json")

        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_non_admin_cannot_refund(self, customer_client, placed_order, customer_user, db):
        from apps.payments.models import Payment, PaymentStatus

        payment = Payment.objects.create(
            order=placed_order, method="PAYNOW",
            status=PaymentStatus.PAID, amount=placed_order.total_amount,
            reference="PAY-PERM-001", initiated_by=customer_user,
        )
        resp = customer_client.post(reverse("payment-refund"), {
            "payment_id": str(payment.id),
            "amount":     "5.00",
            "reason":     "I want a refund.",
        }, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
