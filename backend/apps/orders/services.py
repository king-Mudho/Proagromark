"""
apps/orders/services.py
All order business logic. Views delegate here entirely.
Handles: cart CRUD, checkout validation, state machine transitions,
         commission split, inventory reservation, and notifications.
"""

import logging
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ResourceNotFound, PermissionDeniedError
from apps.core.utils import generate_reference, calculate_commission
from .models import (
    Cart, CartItem, Order, OrderItem,
    OrderStatusEvent, OrderNote, OrderStatus, ORDER_TRANSITIONS,
)

logger = logging.getLogger("apps.orders")


# ─── Cart Service ─────────────────────────────────────────────────────────────

class CartService:

    @staticmethod
    def get_or_create_cart(customer) -> Cart:
        cart, _ = Cart.all_objects.get_or_create(customer=customer)
        return cart

    @staticmethod
    @transaction.atomic
    def add_item(customer, product_id: str, quantity: int) -> CartItem:
        from apps.products.models import Product

        cart = CartService.get_or_create_cart(customer)

        try:
            product = Product.objects.get(id=product_id, status="ACTIVE", is_active=True)
        except Product.DoesNotExist:
            raise ResourceNotFound("Product", str(product_id))

        # Validate quantity using model guard
        ok, reason = product.can_order(quantity)
        if not ok:
            raise BusinessRuleViolation(reason)

        # Check if cart already has an item from a different farmer
        existing_farmer_ids = set(
            CartItem.objects.filter(cart=cart, is_active=True, deleted_at__isnull=True)
            .values_list("product__farmer_id", flat=True)
        )
        if existing_farmer_ids and str(product.farmer_id) not in {str(f) for f in existing_farmer_ids}:
            raise BusinessRuleViolation(
                "Your cart contains items from a different farmer. "
                "Please complete or clear your current cart before adding from another farm."
            )

        # Upsert
        item = CartItem.all_objects.filter(cart=cart, product=product).first()
        if item and item.is_active:
            new_qty = item.quantity + quantity
            ok, reason = product.can_order(new_qty)
            if not ok:
                raise BusinessRuleViolation(reason)
            item.quantity = new_qty
            item.save(update_fields=["quantity", "updated_at"])
        else:
            item = CartItem.objects.create(cart=cart, product=product, quantity=quantity)

        return item

    @staticmethod
    @transaction.atomic
    def update_item(customer, item_id: str, quantity: int) -> CartItem:
        cart = CartService.get_or_create_cart(customer)
        try:
            item = CartItem.objects.get(id=item_id, cart=cart, is_active=True)
        except CartItem.DoesNotExist:
            raise ResourceNotFound("CartItem", item_id)

        ok, reason = item.product.can_order(quantity)
        if not ok:
            raise BusinessRuleViolation(reason)

        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])
        return item

    @staticmethod
    @transaction.atomic
    def remove_item(customer, item_id: str) -> None:
        cart = CartService.get_or_create_cart(customer)
        try:
            item = CartItem.objects.get(id=item_id, cart=cart, is_active=True)
        except CartItem.DoesNotExist:
            raise ResourceNotFound("CartItem", item_id)
        item.soft_delete()

    @staticmethod
    def clear_cart(customer) -> None:
        cart = CartService.get_or_create_cart(customer)
        cart.clear()

    @staticmethod
    def calculate_preview(customer) -> dict:
        cart  = CartService.get_or_create_cart(customer)
        items = list(CartItem.objects.filter(
            cart=cart, is_active=True, deleted_at__isnull=True
        ).select_related("product"))

        if not items:
            raise BusinessRuleViolation("Your cart is empty.")

        gross  = sum(i.subtotal for i in items)
        fee    = Decimal("2.00")  # flat delivery fee (configurable in Phase 7)
        total  = (gross + fee).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        commission_pct = Decimal(str(settings.PLATFORM_COMMISSION_PERCENT))

        return {
            "items":               items,
            "gross_amount":        gross,
            "delivery_fee":        fee,
            "total_amount":        total,
            "commission_percent":  commission_pct,
        }


# ─── Order Service ────────────────────────────────────────────────────────────

class OrderService:

    # ── Checkout ──────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def checkout(customer, delivery_address_id: str, delivery_notes: str = "", notes: str = "") -> Order:
        """
        Converts the customer's cart into an immutable Order.
        Validates stock, reserves inventory, calculates financials, clears cart.
        """
        from apps.accounts.models import UserAddress
        from apps.products.services import InventoryService

        # Load cart items
        cart  = CartService.get_or_create_cart(customer)
        items = list(CartItem.objects.filter(
            cart=cart, is_active=True, deleted_at__isnull=True
        ).select_related("product__farmer"))

        if not items:
            raise BusinessRuleViolation("Your cart is empty. Add products before checking out.")

        # Validate delivery address belongs to this customer
        try:
            address = UserAddress.objects.get(id=delivery_address_id, user=customer, is_active=True)
        except UserAddress.DoesNotExist:
            raise ResourceNotFound("DeliveryAddress", str(delivery_address_id))

        # All items must be from the same farmer (enforced at cart add time, double-check)
        farmer_ids = set(item.product.farmer_id for item in items)
        if len(farmer_ids) != 1:
            raise BusinessRuleViolation(
                "All cart items must be from the same farmer. Please clear your cart and retry."
            )
        farmer = items[0].product.farmer

        # Re-validate each item's availability
        for item in items:
            ok, reason = item.product.can_order(item.quantity)
            if not ok:
                raise BusinessRuleViolation(f"{item.product.name}: {reason}")

        # Calculate financials
        gross           = sum(item.subtotal for item in items)
        delivery_fee    = Decimal("2.00")
        total_amount    = (gross + delivery_fee).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        commission_pct  = Decimal(str(settings.PLATFORM_COMMISSION_PERCENT))
        commission_amt  = (gross * commission_pct / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_amount      = (gross - commission_amt).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        reference = generate_reference("ORD")

        # Create Order
        order = Order.objects.create(
            reference=reference,
            customer=customer,
            farmer=farmer,
            status=OrderStatus.PENDING,
            delivery_address=address,
            delivery_notes=delivery_notes,
            gross_amount=gross,
            delivery_fee=delivery_fee,
            total_amount=total_amount,
            commission_percent=commission_pct,
            commission_amount=commission_amt,
            net_amount=net_amount,
        )

        # Create OrderItems (immutable snapshots)
        for item in items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_name=item.product.name,
                unit=item.product.unit,
                unit_price=item.unit_price,
                quantity=item.quantity,
                subtotal=item.subtotal,
            )
            # Reserve inventory
            InventoryService.reserve(item.product, item.quantity, reference)

        # Record initial status event
        OrderStatusEvent.objects.create(
            order=order,
            from_status="",
            to_status=OrderStatus.PENDING,
            note="Order placed by customer.",
        )

        # Clear cart
        cart.clear()

        # Notify farmer
        from apps.notifications.tasks import notify_farmer_new_order
        notify_farmer_new_order.delay(
            farmer_id=str(farmer.id),
            order_id=str(order.id),
            reference=reference,
        )

        logger.info("Order %s created for farmer %s by customer %s", reference, farmer.id, customer.id)
        return order

    # ── Status Transition ──────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def transition_status(
        order: Order,
        new_status: str,
        user,
        note: str = "",
        cancellation_reason: str = "",
    ) -> Order:
        """Enforce state machine — only valid transitions allowed."""
        can, reason = order.can_transition_to(new_status)
        if not can:
            raise BusinessRuleViolation(reason)

        old_status  = order.status
        order.status = new_status

        # Set timestamp fields
        now = timezone.now()
        if new_status == OrderStatus.ACCEPTED:
            order.accepted_at = now
        elif new_status == OrderStatus.DISPATCHED:
            order.dispatched_at = now
        elif new_status == OrderStatus.DELIVERED:
            order.delivered_at = now
        elif new_status in (OrderStatus.CANCELLED, OrderStatus.REJECTED):
            order.cancelled_at = now
            order.cancelled_by = user
            order.cancellation_reason = cancellation_reason or note
            # Release inventory
            OrderService._release_inventory(order)

        order.save()

        # Record event
        OrderStatusEvent.objects.create(
            order=order,
            from_status=old_status,
            to_status=new_status,
            note=note,
            created_by=user,
        )

        # Notify relevant parties
        from apps.notifications.tasks import notify_order_status_change
        notify_order_status_change.delay(
            order_id=str(order.id),
            old_status=old_status,
            new_status=new_status,
        )

        logger.info(
            "Order %s: %s → %s by user %s",
            order.reference, old_status, new_status, user.id,
        )
        return order

    @staticmethod
    def _release_inventory(order: Order) -> None:
        from apps.products.services import InventoryService
        for item in order.items.all():
            try:
                InventoryService.release(item.product, item.quantity, order.reference)
            except Exception as e:
                logger.error(
                    "Failed to release inventory for item %s in order %s: %s",
                    item.id, order.reference, e,
                )

    # ── Fetch helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def get_customer_orders(customer, status: str = None):
        qs = Order.objects.filter(customer=customer).select_related(
            "farmer__user", "delivery_address"
        ).prefetch_related("items")
        if status:
            qs = qs.filter(status=status)
        return qs.order_by("-created_at")

    @staticmethod
    def get_farmer_orders(farmer, status: str = None):
        qs = Order.objects.filter(farmer=farmer).select_related(
            "customer", "delivery_address"
        ).prefetch_related("items")
        if status:
            qs = qs.filter(status=status)
        return qs.order_by("-created_at")

    @staticmethod
    def get_order_for_customer(order_id: str, customer) -> Order:
        try:
            return Order.objects.select_related(
                "farmer__user", "customer", "delivery_address"
            ).prefetch_related("items", "status_events__created_by").get(
                id=order_id, customer=customer
            )
        except Order.DoesNotExist:
            raise ResourceNotFound("Order", order_id)

    @staticmethod
    def get_order_for_farmer(order_id: str, farmer) -> Order:
        try:
            return Order.objects.select_related(
                "farmer__user", "customer", "delivery_address"
            ).prefetch_related("items", "status_events__created_by").get(
                id=order_id, farmer=farmer
            )
        except Order.DoesNotExist:
            raise ResourceNotFound("Order", order_id)

    # ── Notes ──────────────────────────────────────────────────────────────────

    @staticmethod
    def add_note(order: Order, author, body: str, visible_to_customer: bool = False) -> OrderNote:
        return OrderNote.objects.create(
            order=order,
            author=author,
            body=body,
            is_visible_to_customer=visible_to_customer,
        )

    # ── Cancel (customer-initiated) ────────────────────────────────────────────

    @staticmethod
    def customer_cancel(order: Order, customer, reason: str) -> Order:
        """Customers can only cancel PENDING orders."""
        if order.status != OrderStatus.PENDING:
            raise BusinessRuleViolation(
                f"Orders can only be cancelled while PENDING. Current status: {order.status}."
            )
        return OrderService.transition_status(
            order=order,
            new_status=OrderStatus.CANCELLED,
            user=customer,
            cancellation_reason=reason,
        )
