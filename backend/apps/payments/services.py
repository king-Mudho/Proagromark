"""
apps/payments/services.py
All payment business logic. Orchestrates gateway calls, DB updates, order transitions,
split calculations, and notifications.
"""

import logging
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ResourceNotFound, PaymentError
from apps.core.utils import generate_reference
from .models import Payment, PaymentSplit, Refund, WebhookLog, PaymentStatus, RefundStatus
from . import gateway

logger = logging.getLogger("apps.payments")


class PaymentService:

    # ── Initiate ──────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def initiate(
        order,
        method: str,
        user,
        mobile_number: str = "",
        return_url: str = "",
    ) -> Payment:
        """
        Create a Payment record and call the appropriate gateway.
        Returns the Payment object (with redirect_url or poll_url populated).
        """
        # Guard: order must not already have a confirmed payment
        if hasattr(order, "payment"):
            existing = order.payment
            if existing.status == PaymentStatus.PAID:
                raise BusinessRuleViolation("This order has already been paid.")
            if existing.is_pending_confirmation:
                raise BusinessRuleViolation(
                    "A payment is already in progress for this order. "
                    "Please complete or cancel it before initiating a new one."
                )
            # Reuse existing payment record — update it
            payment = existing
        else:
            payment = Payment(order=order, initiated_by=user)

        reference = generate_reference("PAY")
        result_url = settings.PAYNOW_RESULT_URL
        if not return_url:
            return_url = settings.PAYNOW_RETURN_URL

        payment.method        = method
        payment.amount        = order.total_amount
        payment.currency      = "USD"
        payment.reference     = reference
        payment.status        = PaymentStatus.INITIATED
        payment.mobile_number = mobile_number

        if method == "PAYNOW":
            result = gateway.initiate_web_payment(
                reference=reference,
                amount=order.total_amount,
                email=order.customer.email,
                return_url=f"{return_url}?ref={reference}",
                result_url=result_url,
                description=f"Proagromark Order {order.reference}",
            )
        elif method in ("ECOCASH", "ONEMONEY"):
            result = gateway.initiate_mobile_payment(
                reference=reference,
                amount=order.total_amount,
                email=order.customer.email,
                mobile_number=mobile_number,
                method=method.lower(),
                result_url=result_url,
                description=f"Proagromark Order {order.reference}",
            )
        elif method == "CASH":
            # Cash on delivery — no gateway call
            payment.status = PaymentStatus.AWAITING
            payment.save()
            logger.info("Cash payment initiated for order %s", order.reference)
            return payment
        else:
            raise BusinessRuleViolation(f"Unsupported payment method: {method}")

        if not result.success:
            payment.status = PaymentStatus.FAILED
            payment.save()
            raise PaymentError(f"Payment initiation failed: {result.error}")

        payment.paynow_redirect_url = result.redirect_url
        payment.paynow_poll_url     = result.poll_url
        payment.provider_reference  = result.paynow_reference
        payment.status              = PaymentStatus.AWAITING
        payment.next_poll_at        = timezone.now() + timezone.timedelta(seconds=30)
        payment.save()

        logger.info("Payment %s initiated for order %s via %s", reference, order.reference, method)
        return payment

    # ── Confirm payment ───────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def confirm_payment(payment: Payment, confirmation_data: dict = None) -> Payment:
        """
        Mark payment as PAID, create PaymentSplit, advance order status to ACCEPTED.
        Called by webhook handler or successful poll.
        """
        if payment.status == PaymentStatus.PAID:
            return payment  # idempotent

        payment.status           = PaymentStatus.PAID
        payment.confirmed_at     = timezone.now()
        payment.confirmation_data = confirmation_data or {}
        payment.save(update_fields=["status", "confirmed_at", "confirmation_data", "updated_at"])

        # Create payment split
        order              = payment.order
        commission_pct     = order.commission_percent
        commission_amt     = order.commission_amount
        net_farmer         = order.net_amount

        PaymentSplit.objects.get_or_create(
            payment=payment,
            defaults={
                "farmer":             order.farmer,
                "gross_amount":       order.gross_amount,
                "commission_percent": commission_pct,
                "commission_amount":  commission_amt,
                "net_farmer_amount":  net_farmer,
            },
        )

        # Advance order to ACCEPTED (farmer is now notified it's confirmed)
        from apps.orders.services import OrderService
        try:
            OrderService.transition_status(
                order=order,
                new_status="ACCEPTED",
                user=payment.initiated_by,
                note="Payment confirmed — order automatically accepted.",
            )
        except Exception as e:
            logger.warning("Could not auto-accept order %s after payment: %s", order.reference, e)

        # Notify customer
        from apps.notifications.tasks import notify_payment_confirmed
        notify_payment_confirmed.delay(
            order_id=str(order.id),
            payment_id=str(payment.id),
        )

        logger.info("Payment %s confirmed for order %s", payment.reference, order.reference)
        return payment

    # ── Fail payment ──────────────────────────────────────────────────────────

    @staticmethod
    def fail_payment(payment: Payment, reason: str = "") -> Payment:
        payment.status = PaymentStatus.FAILED
        payment.confirmation_data = {"failure_reason": reason}
        payment.save(update_fields=["status", "confirmation_data", "updated_at"])

        from apps.notifications.tasks import notify_payment_failed
        notify_payment_failed.delay(
            order_id=str(payment.order_id),
            reason=reason,
        )

        logger.info("Payment %s failed: %s", payment.reference, reason)
        return payment

    # ── Poll status ───────────────────────────────────────────────────────────

    @staticmethod
    def poll_and_update(payment: Payment) -> Payment:
        """
        Poll Paynow for current status and update the payment accordingly.
        Called by Celery task every N seconds for AWAITING payments.
        """
        if not payment.paynow_poll_url:
            return payment

        result = gateway.poll_payment_status(
            payment.paynow_poll_url,
            settings.PAYNOW_INTEGRATION_KEY,
        )

        payment.last_polled_at = timezone.now()
        payment.retry_count   += 1

        if result.paid:
            PaymentService.confirm_payment(payment, confirmation_data=result.raw)
        else:
            cancelled_statuses = {"cancelled", "disputed", "refunded"}
            if result.status.lower() in cancelled_statuses:
                PaymentService.fail_payment(payment, reason=result.status)
            else:
                # Still waiting — schedule next poll with exponential backoff
                backoff_seconds = min(30 * (2 ** payment.retry_count), 300)
                payment.next_poll_at = timezone.now() + timezone.timedelta(seconds=backoff_seconds)
                payment.save(update_fields=["last_polled_at", "retry_count", "next_poll_at"])

        return payment

    # ── Retry ─────────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def retry_payment(payment: Payment, user) -> Payment:
        """Customer retries a failed payment."""
        if not payment.can_retry:
            raise BusinessRuleViolation(
                f"This payment cannot be retried. Status: {payment.status}, "
                f"Retry count: {payment.retry_count}/5."
            )

        return PaymentService.initiate(
            order=payment.order,
            method=payment.method,
            user=user,
            mobile_number=payment.mobile_number,
        )

    # ── Webhook processing ────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def process_paynow_webhook(raw_payload: dict, headers: dict, ip: str) -> bool:
        """
        Process an inbound Paynow result URL webhook.
        Verifies hash, finds payment, confirms or fails it.
        Returns True if processed successfully.
        """
        log = WebhookLog.objects.create(
            source="PAYNOW",
            payment_ref=raw_payload.get("reference", ""),
            raw_payload=raw_payload,
            headers=dict(headers),
            ip_address=ip,
        )

        try:
            is_valid, cleaned = gateway.verify_paynow_webhook(dict(raw_payload))
            if not is_valid:
                log.processing_error = "Invalid webhook hash — rejected."
                log.save(update_fields=["processing_error"])
                logger.warning("Paynow webhook hash validation failed from IP %s", ip)
                return False

            reference = cleaned.get("reference", "")
            status    = cleaned.get("status", "").lower()

            try:
                payment = Payment.objects.select_for_update().get(reference=reference)
            except Payment.DoesNotExist:
                log.processing_error = f"Payment reference not found: {reference}"
                log.save(update_fields=["processing_error"])
                return False

            if status in ("paid", "awaiting delivery"):
                PaymentService.confirm_payment(payment, confirmation_data=cleaned)
            else:
                PaymentService.fail_payment(payment, reason=status)

            log.processed = True
            log.save(update_fields=["processed"])
            return True

        except Exception as e:
            log.processing_error = str(e)
            log.save(update_fields=["processing_error"])
            logger.exception("Webhook processing error: %s", e)
            return False

    # ── Refund ────────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def initiate_refund(payment: Payment, amount: Decimal, reason: str, user) -> Refund:
        """
        Initiate a refund. For now records in DB and flags for manual processing.
        In production, this would call Paynow's refund API when available.
        """
        if payment.status not in (PaymentStatus.PAID, PaymentStatus.PARTIAL_REFUND):
            raise BusinessRuleViolation(
                f"Cannot refund a payment with status '{payment.status}'."
            )

        total_refunded = sum(
            r.amount for r in payment.refunds.filter(
                status__in=(RefundStatus.PENDING, RefundStatus.PROCESSING, RefundStatus.COMPLETED)
            )
        )
        available = payment.amount - total_refunded
        if amount > available:
            raise BusinessRuleViolation(
                f"Refund amount ${amount} exceeds available refundable amount ${available}."
            )

        refund = Refund.objects.create(
            payment=payment,
            amount=amount,
            reason=reason,
            status=RefundStatus.PENDING,
            initiated_by=user,
        )

        # Update payment status
        if amount >= available:
            payment.status = PaymentStatus.REFUNDED
        else:
            payment.status = PaymentStatus.PARTIAL_REFUND
        payment.save(update_fields=["status", "updated_at"])

        from apps.notifications.tasks import notify_refund_initiated
        notify_refund_initiated.delay(
            order_id=str(payment.order_id),
            amount=str(amount),
        )

        return refund

    # ── Fetch helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def get_payment_for_order(order_id: str, user) -> Payment:
        try:
            payment = Payment.objects.select_related(
                "order__customer", "order__farmer", "split"
            ).get(order_id=order_id)
        except Payment.DoesNotExist:
            raise ResourceNotFound("Payment")

        # Only customer, farmer, or admin can see it
        order = payment.order
        if not (
            str(order.customer_id) == str(user.id) or
            str(order.farmer.user_id) == str(user.id) or
            user.role == "ADMIN"
        ):
            raise PermissionDeniedError("You do not have permission to view this payment.")

        return payment


from apps.core.exceptions import PermissionDeniedError
