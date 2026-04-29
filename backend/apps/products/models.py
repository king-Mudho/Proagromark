"""
apps/products/models.py

Full product system:
  - ProductCategory (hierarchical, with slugs)
  - Product (multi-image, unit-aware, status machine, tenant-scoped)
  - ProductImage (ordered, primary flag)
  - InventoryLog (full audit trail for stock changes)
  - PriceHistory (every price change recorded)
  - ProductTag (flexible tagging)
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils.text import slugify

from apps.core.models import BaseModel, ActiveManager


# ─── Unit Choices ──────────────────────────────────────────────────────────────

class ProductUnit(models.TextChoices):
    KG     = "KG",     "Kilogram"
    TONNE  = "TONNE",  "Tonne"
    LITRE  = "LITRE",  "Litre"
    PIECE  = "PIECE",  "Piece"
    BUNDLE = "BUNDLE", "Bundle"
    BAG    = "BAG",    "Bag (50kg)"
    BOX    = "BOX",    "Box"
    DOZEN  = "DOZEN",  "Dozen"
    CRATE  = "CRATE",  "Crate"


# ─── Product Status ────────────────────────────────────────────────────────────

class ProductStatus(models.TextChoices):
    DRAFT         = "DRAFT",         "Draft"
    ACTIVE        = "ACTIVE",        "Active"
    OUT_OF_STOCK  = "OUT_OF_STOCK",  "Out of Stock"
    ARCHIVED      = "ARCHIVED",      "Archived"


# ─── Product Category ──────────────────────────────────────────────────────────

class ProductCategory(BaseModel):
    """
    Hierarchical categories (parent → child).
    E.g. "Produce" → "Vegetables" → "Leafy Greens"
    """

    name        = models.CharField(max_length=100, unique=True)
    slug        = models.SlugField(max_length=120, unique=True, blank=True, db_index=True)
    description = models.TextField(blank=True, default="")
    icon        = models.CharField(max_length=10, blank=True, default="🌿")  # emoji
    image       = models.ImageField(upload_to="categories/", null=True, blank=True)
    parent      = models.ForeignKey(
        "self", on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="children",
    )
    display_order = models.PositiveSmallIntegerField(default=0, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table  = "products_category"
        ordering  = ["display_order", "name"]
        verbose_name_plural = "Product Categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def full_path(self) -> str:
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name


# ─── Product ───────────────────────────────────────────────────────────────────

class Product(BaseModel):
    """
    Core product listing. Owned by a FarmerProfile.
    Strict tenant isolation: every queryset MUST filter by farmer.
    """

    farmer      = models.ForeignKey(
        "farmers.FarmerProfile",
        on_delete=models.CASCADE,
        related_name="products",
        db_index=True,
    )
    category    = models.ForeignKey(
        ProductCategory, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="products",
    )

    # Core fields
    name        = models.CharField(max_length=200, db_index=True)
    description = models.TextField(blank=True, default="")
    sku         = models.CharField(max_length=50, blank=True, default="", db_index=True)

    # Pricing
    price       = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    unit        = models.CharField(max_length=20, choices=ProductUnit.choices, default=ProductUnit.KG)
    compare_at_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Original/crossed-out price for showing discounts."
    )

    # Inventory
    stock_quantity          = models.PositiveIntegerField(default=0, db_index=True)
    minimum_order_quantity  = models.PositiveIntegerField(default=1)
    maximum_order_quantity  = models.PositiveIntegerField(null=True, blank=True)
    low_stock_threshold     = models.PositiveIntegerField(default=10)

    # Status
    status      = models.CharField(
        max_length=20, choices=ProductStatus.choices,
        default=ProductStatus.DRAFT, db_index=True
    )

    # Metrics (denormalized, updated async)
    rating      = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    review_count = models.PositiveIntegerField(default=0)
    view_count  = models.PositiveIntegerField(default=0)
    order_count = models.PositiveIntegerField(default=0)

    # SEO / Search
    tags        = models.JSONField(default=list)  # ["organic", "fresh", "seasonal"]
    is_featured = models.BooleanField(default=False, db_index=True)
    is_organic  = models.BooleanField(default=False, db_index=True)

    # Harvest info
    harvest_date        = models.DateField(null=True, blank=True)
    best_before_date    = models.DateField(null=True, blank=True)
    origin_location     = models.CharField(max_length=200, blank=True, default="")

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "products_product"
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["farmer", "status"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["status", "is_featured"]),
            models.Index(fields=["price"]),
        ]

    def __str__(self):
        return f"{self.name} — {self.farmer.display_name}"

    @property
    def primary_image(self):
        return self.images.filter(is_primary=True).first() or self.images.first()

    @property
    def is_in_stock(self) -> bool:
        return self.stock_quantity > 0 and self.status == ProductStatus.ACTIVE

    @property
    def is_low_stock(self) -> bool:
        return 0 < self.stock_quantity <= self.low_stock_threshold

    @property
    def discount_percent(self) -> int | None:
        if self.compare_at_price and self.compare_at_price > self.price:
            return int(((self.compare_at_price - self.price) / self.compare_at_price) * 100)
        return None

    def can_order(self, quantity: int) -> tuple[bool, str]:
        """Returns (can_order: bool, reason: str)."""
        if self.status != ProductStatus.ACTIVE:
            return False, "This product is not available."
        if quantity < self.minimum_order_quantity:
            return False, f"Minimum order is {self.minimum_order_quantity} {self.unit}."
        if self.maximum_order_quantity and quantity > self.maximum_order_quantity:
            return False, f"Maximum order is {self.maximum_order_quantity} {self.unit}."
        if quantity > self.stock_quantity:
            return False, f"Only {self.stock_quantity} {self.unit} available."
        return True, ""


# ─── Product Image ─────────────────────────────────────────────────────────────

class ProductImage(BaseModel):
    """Ordered images for a product. One primary flag."""

    product       = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image         = models.ImageField(upload_to="products/%Y/%m/")
    alt_text      = models.CharField(max_length=200, blank=True, default="")
    is_primary    = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "products_image"
        ordering = ["display_order", "-is_primary"]

    def __str__(self):
        return f"Image for {self.product.name} ({'primary' if self.is_primary else 'secondary'})"

    def save(self, *args, **kwargs):
        # Ensure exactly one primary image per product
        if self.is_primary:
            ProductImage.objects.filter(
                product=self.product, is_primary=True
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


# ─── Inventory Log ─────────────────────────────────────────────────────────────

class InventoryLog(models.Model):
    """
    Immutable audit trail for every stock change.
    Created by signals and the inventory service — never directly by views.
    """

    class ChangeReason(models.TextChoices):
        MANUAL_ADJUSTMENT = "MANUAL_ADJUSTMENT", "Manual Adjustment"
        ORDER_PLACED      = "ORDER_PLACED",       "Order Placed"
        ORDER_CANCELLED   = "ORDER_CANCELLED",    "Order Cancelled"
        ORDER_RETURNED    = "ORDER_RETURNED",     "Order Returned"
        RESTOCK           = "RESTOCK",            "Restock"
        CORRECTION        = "CORRECTION",         "Correction"

    id          = models.AutoField(primary_key=True)
    product     = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="inventory_logs")
    quantity_before = models.IntegerField()
    quantity_change = models.IntegerField()          # + for stock-in, - for stock-out
    quantity_after  = models.IntegerField()
    reason          = models.CharField(max_length=30, choices=ChangeReason.choices)
    reference       = models.CharField(max_length=50, blank=True)  # e.g. order reference
    notes           = models.TextField(blank=True, default="")
    created_by      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="inventory_changes"
    )
    created_at      = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "products_inventory_log"
        ordering = ["-created_at"]

    def __str__(self):
        sign = "+" if self.quantity_change >= 0 else ""
        return f"{self.product.name}: {sign}{self.quantity_change} [{self.reason}]"


# ─── Price History ─────────────────────────────────────────────────────────────

class PriceHistory(models.Model):
    """
    Records every price change. Enables price trend analytics.
    Immutable — created by the product service on every price update.
    """

    id          = models.AutoField(primary_key=True)
    product     = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="price_history")
    old_price   = models.DecimalField(max_digits=10, decimal_places=2)
    new_price   = models.DecimalField(max_digits=10, decimal_places=2)
    changed_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "products_price_history"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product.name}: ${self.old_price} → ${self.new_price}"
