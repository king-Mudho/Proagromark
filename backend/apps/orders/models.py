"""
apps/orders/models.py

Full order system:
  - Cart (server-side cart per customer)
  - CartItem (product + quantity)
  - Order (strict state machine enforcement)
  - OrderItem (snapshot of product price at order time)
  - OrderStatusEvent (immutable timeline for every state change)
  - OrderNote (internal farmer/admin notes on an order)
"""

import uuid
from decimal import Decimal

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone

from apps.core.models import BaseModel, ActiveManager


# ─── Order Status ─────────────────────────────────────────────────────────────

class OrderStatus(models.TextChoices):
    PENDING    = "PENDING",    "Pending"       # customer placed, awaiting farmer
    ACCEPTED   = "ACCEPTED",   "Accepted"      # farmer accepted
    PROCESSING = "PROCESSING", "Processing"    # farmer preparing
    READY      = "READY",      "Ready"         # ready for pickup/dispatch
    DISPATCHED = "DISPATCHED", "Dispatched"    # driver picked up
    DELIVERED  = "DELIVERED",  "Delivered"     # customer received
    REJECTED   = "REJECTED",   "Rejected"      # farmer rejected
    CANCELLED  = "CANCELLED",  "Cancelled"     # customer or system cancelled

# Valid forward transitions (strict machine)
ORDER_TRANSITIONS: dict[str, list[str]] = {
    "PENDING":    ["ACCEPTED", "REJECTED", "CANCELLED"],
    "ACCEPTED":   ["PROCESSING", "CANCELLED"],
    "PROCESSING": ["READY", "CANCELLED"],
    "READY":      ["DISPATCHED", "CANCELLED"],
    "DISPATCHED": ["DELIVERED"],
    "DELIVERED":  [],   # terminal
    "REJECTED":   [],   # terminal
    "CANCELLED":  [],   # terminal
}


# ─── Server-Side Cart ─────────────────────────────────────────────────────────

class Cart(BaseModel):
    """
    Server-side cart persisted per customer.
    One cart per customer at a time.
    Used for checkout validation and offline sync.
    """

    customer = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart",
    )
    notes = models.TextField(blank=True, default="")

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "orders_cart"

    def __str__(self):
        return f"Cart({self.customer.full_name})"

    @property
    def total(self) -> Decimal:
        return sum(item.subtotal for item in self.items.filter(is_active=True))

    @property
    def item_count(self) -> int:
        return self.items.filter(is_active=True).count()

    def clear(self):
        self.items.filter(is_active=True).update(is_active=False, deleted_at=timezone.now())


class CartItem(BaseModel):
    """Line item in a customer's cart."""

    cart     = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product  = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "orders_cart_item"
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product"],
                condition=models.Q(is_active=True, deleted_at__isnull=True),
                name="unique_active_cart_item",
            )
        ]

    def __str__(self):
        return f"{self.quantity}x {self.product.name}"

    @property
    def unit_price(self) -> Decimal:
        return self.product.price

    @property
    def subtotal(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))


# ─── Order ────────────────────────────────────────────────────────────────────

class Order(BaseModel):
    """
    Placed order. Immutable financial snapshot of cart at checkout time.
    Status transitions are strictly enforced via the service layer.
    """

    reference        = models.CharField(max_length=50, unique=True, db_index=True)

    customer         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="customer_orders",
    )
    farmer           = models.ForeignKey(
        "farmers.FarmerProfile",
        on_delete=models.PROTECT,
        related_name="orders",
    )

    # Status machine
    status           = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
        db_index=True,
    )

    # Delivery
    delivery_address = models.ForeignKey(
        "accounts.UserAddress",
        on_delete=models.PROTECT,
        null=True, blank=True,
        related_name="orders",
    )
    delivery_notes   = models.TextField(blank=True, default="")
    estimated_delivery_date = models.DateField(null=True, blank=True)

    # Financials — snapshot at checkout (immutable after creation)
    gross_amount     = models.DecimalField(max_digits=12, decimal_places=2)   # sum of items
    delivery_fee     = models.DecimalField(max_digits=8,  decimal_places=2, default=0)
    discount_amount  = models.DecimalField(max_digits=8,  decimal_places=2, default=0)
    total_amount     = models.DecimalField(max_digits=12, decimal_places=2)   # what customer pays

    # Split payment fields (calculated from gross_amount)
    commission_percent  = models.DecimalField(max_digits=5, decimal_places=2, default=10)
    commission_amount   = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net_amount          = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Timestamps
    accepted_at   = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_at  = models.DateTimeField(null=True, blank=True)
    cancelled_at  = models.DateTimeField(null=True, blank=True)

    # Cancellation
    cancellation_reason  = models.TextField(blank=True, default="")
    cancelled_by         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="cancelled_orders",
    )

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "orders_order"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["farmer",   "status"]),
            models.Index(fields=["status",   "created_at"]),
        ]

    def __str__(self):
        return f"Order {self.reference} [{self.status}]"

    def can_transition_to(self, new_status: str) -> tuple[bool, str]:
        allowed = ORDER_TRANSITIONS.get(self.status, [])
        if new_status in allowed:
            return True, ""
        return False, (
            f"Cannot move from '{self.status}' to '{new_status}'. "
            f"Allowed: {allowed or ['none — terminal state']}."
        )


# ─── Order Item ───────────────────────────────────────────────────────────────

class OrderItem(BaseModel):
    """
    Immutable snapshot of a product line at checkout.
    Preserves price even if the product changes later.
    """

    order      = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product    = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT, related_name="order_items"
    )

    # Snapshot fields — never update after creation
    product_name  = models.CharField(max_length=200)
    unit          = models.CharField(max_length=20)
    unit_price    = models.DecimalField(max_digits=10, decimal_places=2)
    quantity      = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    subtotal      = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "orders_order_item"

    def __str__(self):
        return f"{self.quantity}x {self.product_name} @ ${self.unit_price}"


# ─── Order Status Event (Timeline) ────────────────────────────────────────────

class OrderStatusEvent(models.Model):
    """
    Immutable event log for every status transition.
    Powers the order timeline UI for both customer and farmer.
    """

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order       = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_events")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status   = models.CharField(max_length=20, choices=OrderStatus.choices)
    note        = models.TextField(blank=True, default="")
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "orders_status_event"
        ordering = ["created_at"]

    def __str__(self):
        return f"Order {self.order.reference}: {self.from_status} → {self.to_status}"


# ─── Order Note ───────────────────────────────────────────────────────────────

class OrderNote(BaseModel):
    """Internal notes on an order — visible only to farmer/admin."""

    order      = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="notes")
    author     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    body       = models.TextField()
    is_visible_to_customer = models.BooleanField(default=False)

    class Meta:
        db_table = "orders_note"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Note on {self.order.reference} by {self.author}"
