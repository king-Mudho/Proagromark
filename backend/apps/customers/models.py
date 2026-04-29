"""
apps/customers/models.py
CustomerProfile, Wishlist, SearchHistory, and product review model.
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

from apps.core.models import BaseModel, ActiveManager


class CustomerProfile(BaseModel):
    """
    Extended profile for CUSTOMER role users.
    Auto-created by accounts.signals when a CUSTOMER user registers.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile",
    )

    # Preferences
    preferred_province = models.CharField(max_length=100, blank=True, default="")
    preferred_categories = models.JSONField(default=list)

    # Stats
    total_orders      = models.PositiveIntegerField(default=0)
    total_spent       = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    loyalty_points    = models.PositiveIntegerField(default=0)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table     = "customers_profile"
        verbose_name = "Customer Profile"

    def __str__(self):
        return f"Customer: {self.user.full_name}"


class WishlistItem(BaseModel):
    """Products a customer has saved/wishlisted."""

    customer = models.ForeignKey(
        CustomerProfile, on_delete=models.CASCADE, related_name="wishlist_items"
    )
    product  = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE, related_name="wishlisted_by"
    )

    class Meta:
        db_table = "customers_wishlist_item"
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "product"],
                name="unique_wishlist_item",
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer.user.full_name} → {self.product.name}"


class SearchHistory(BaseModel):
    """Stores customer search queries for personalisation and autocomplete."""

    customer   = models.ForeignKey(
        CustomerProfile, on_delete=models.CASCADE, related_name="search_history"
    )
    query      = models.CharField(max_length=255, db_index=True)
    result_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "customers_search_history"
        ordering = ["-created_at"]

    def __str__(self):
        return f'"{self.query}" by {self.customer.user.full_name}'


class ProductReview(BaseModel):
    """
    Customer review for a product.
    Tied to a delivered order item — customers can only review products they purchased.
    """

    customer   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="product_reviews"
    )
    product    = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE, related_name="reviews"
    )
    order      = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE, related_name="product_reviews"
    )
    score      = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title      = models.CharField(max_length=150, blank=True, default="")
    body       = models.TextField(blank=True, default="")
    is_verified_purchase = models.BooleanField(default=True)

    class Meta:
        db_table = "customers_product_review"
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "product", "order"],
                name="unique_review_per_order_product",
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.score}/5 — {self.product.name} by {self.customer.full_name}"
