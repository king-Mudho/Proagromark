"""
apps/products/services.py
All product business logic. Views delegate here.
Handles: CRUD with tenant isolation, inventory, price history, search, image management.
"""

import logging
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Q, F
from django.utils import timezone

from apps.core.exceptions import (
    BusinessRuleViolation,
    PermissionDeniedError,
    ResourceNotFound,
)
from .models import (
    Product, ProductCategory, ProductImage,
    InventoryLog, PriceHistory, ProductStatus,
)

logger = logging.getLogger("apps.products")


# ─── Category Service ─────────────────────────────────────────────────────────

class CategoryService:

    @staticmethod
    def list_root_categories():
        return (
            ProductCategory.objects
            .filter(parent__isnull=True, is_active=True)
            .prefetch_related("children")
            .order_by("display_order", "name")
        )

    @staticmethod
    def list_all():
        return ProductCategory.objects.filter(is_active=True).order_by("display_order", "name")

    @staticmethod
    def get(slug: str) -> ProductCategory:
        try:
            return ProductCategory.objects.get(slug=slug, is_active=True)
        except ProductCategory.DoesNotExist:
            raise ResourceNotFound("Category", slug)


# ─── Product Service ──────────────────────────────────────────────────────────

class ProductService:

    # ── Tenant-scoped get ─────────────────────────────────────────────────────

    @staticmethod
    def get_farmer_product(product_id: str, farmer) -> Product:
        """
        Fetch a product that belongs to the requesting farmer.
        Raises PermissionDeniedError if the product belongs to another farmer.
        """
        try:
            return Product.all_objects.select_related(
                "farmer", "category"
            ).prefetch_related("images").get(id=product_id, farmer=farmer)
        except Product.DoesNotExist:
            raise ResourceNotFound("Product", str(product_id))

    @staticmethod
    def get_public_product(product_id: str) -> Product:
        """Public-facing product fetch — only ACTIVE products from APPROVED farmers."""
        try:
            return (
                Product.objects
                .select_related("farmer__user", "category")
                .prefetch_related("images")
                .get(
                    id=product_id,
                    status=ProductStatus.ACTIVE,
                    farmer__kyc_status="APPROVED",
                    farmer__is_active=True,
                )
            )
        except Product.DoesNotExist:
            raise ResourceNotFound("Product", str(product_id))

    # ── Create ────────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def create_product(farmer, data: dict, user) -> Product:
        if not farmer.is_approved:
            raise BusinessRuleViolation(
                "Your KYC must be approved before listing products."
            )

        category_id = data.pop("category_id", None)
        category    = None
        if category_id:
            try:
                category = ProductCategory.objects.get(id=category_id, is_active=True)
            except ProductCategory.DoesNotExist:
                raise ResourceNotFound("Category", str(category_id))

        product = Product.objects.create(
            farmer=farmer,
            category=category,
            status=ProductStatus.DRAFT,
            **data,
        )

        # Record initial inventory log
        if product.stock_quantity > 0:
            InventoryService.log_change(
                product=product,
                quantity_change=product.stock_quantity,
                reason=InventoryLog.ChangeReason.RESTOCK,
                notes="Initial stock on product creation.",
                created_by=user,
            )

        # Update farmer product count
        from django.db.models import F
        farmer.__class__.objects.filter(pk=farmer.pk).update(
            total_products=F("total_products") + 1
        )

        logger.info("Product %s created by farmer %s", product.id, farmer.id)
        return product

    # ── Update ────────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def update_product(product: Product, data: dict, user) -> Product:
        old_price = product.price

        category_id = data.pop("category_id", None)
        if category_id is not None:
            if category_id:
                try:
                    product.category = ProductCategory.objects.get(id=category_id, is_active=True)
                except ProductCategory.DoesNotExist:
                    raise ResourceNotFound("Category", str(category_id))
            else:
                product.category = None

        for field, value in data.items():
            setattr(product, field, value)

        product.save()

        # Track price change
        new_price = product.price
        if old_price != new_price:
            PriceHistory.objects.create(
                product=product,
                old_price=old_price,
                new_price=new_price,
                changed_by=user,
            )

        return product

    # ── Status transition ─────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def set_status(product: Product, new_status: str, user) -> Product:
        old_status = product.status

        # Guard: cannot publish with zero stock
        if new_status == ProductStatus.ACTIVE and product.stock_quantity == 0:
            raise BusinessRuleViolation(
                "Cannot publish a product with zero stock. Add inventory first."
            )

        # Guard: must have at least one image to go ACTIVE
        if new_status == ProductStatus.ACTIVE and not product.images.filter(is_active=True).exists():
            raise BusinessRuleViolation(
                "Cannot publish a product without at least one image."
            )

        product.status = new_status
        product.save(update_fields=["status", "updated_at"])

        logger.info(
            "Product %s status: %s → %s by user %s",
            product.id, old_status, new_status, user.id,
        )
        return product

    # ── Delete ────────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def delete_product(product: Product, farmer) -> None:
        # Cannot delete if active orders exist
        from apps.orders.models import Order
        if Order.objects.filter(
            items__product=product,
            status__in=["PENDING", "ACCEPTED", "PROCESSING", "READY", "DISPATCHED"],
        ).exists():
            raise BusinessRuleViolation(
                "Cannot delete a product with active orders. Archive it instead."
            )
        product.soft_delete()
        farmer.__class__.objects.filter(pk=farmer.pk).update(
            total_products=F("total_products") - 1
        )

    # ── Farmer product list ───────────────────────────────────────────────────

    @staticmethod
    def list_farmer_products(farmer, filters: dict = None):
        qs = (
            Product.all_objects
            .filter(farmer=farmer, deleted_at__isnull=True)
            .select_related("category")
            .prefetch_related("images")
            .order_by("-created_at")
        )
        if filters:
            if filters.get("status"):
                qs = qs.filter(status=filters["status"])
            if filters.get("search"):
                qs = qs.filter(name__icontains=filters["search"])
        return qs

    # ── Public marketplace search ─────────────────────────────────────────────

    @staticmethod
    def search_marketplace(filters: dict):
        qs = (
            Product.objects
            .filter(
                status=ProductStatus.ACTIVE,
                farmer__kyc_status="APPROVED",
                farmer__is_active=True,
                farmer__is_accepting_orders=True,
            )
            .select_related("farmer__user", "category")
            .prefetch_related("images")
        )

        if filters.get("search"):
            term = filters["search"]
            qs = qs.filter(
                Q(name__icontains=term) |
                Q(description__icontains=term) |
                Q(tags__icontains=term) |
                Q(farmer__farm_name__icontains=term) |
                Q(category__name__icontains=term)
            )

        if filters.get("category"):
            qs = qs.filter(category__slug=filters["category"])

        if filters.get("farmer_id"):
            qs = qs.filter(farmer__id=filters["farmer_id"])

        if filters.get("min_price") is not None:
            qs = qs.filter(price__gte=filters["min_price"])

        if filters.get("max_price") is not None:
            qs = qs.filter(price__lte=filters["max_price"])

        if filters.get("unit"):
            qs = qs.filter(unit=filters["unit"])

        if filters.get("is_organic") is not None:
            qs = qs.filter(is_organic=filters["is_organic"])

        if filters.get("is_featured") is not None:
            qs = qs.filter(is_featured=filters["is_featured"])

        if filters.get("in_stock"):
            qs = qs.filter(stock_quantity__gt=0)

        if filters.get("province"):
            qs = qs.filter(farmer__province__icontains=filters["province"])

        ordering = filters.get("ordering", "-created_at")
        allowed  = {"price", "-price", "rating", "-rating", "-created_at", "name"}
        if ordering in allowed:
            qs = qs.order_by(ordering)

        return qs

    # ── Increment view count ──────────────────────────────────────────────────

    @staticmethod
    def increment_view(product_id: str) -> None:
        Product.all_objects.filter(id=product_id).update(view_count=F("view_count") + 1)


# ─── Image Service ─────────────────────────────────────────────────────────────

class ImageService:

    @staticmethod
    @transaction.atomic
    def add_image(product: Product, image_file, alt_text: str, is_primary: bool, display_order: int) -> ProductImage:
        # Cap at 8 images per product
        if product.images.filter(is_active=True).count() >= 8:
            raise BusinessRuleViolation("Maximum 8 images per product.")

        # If no images yet, first upload is always primary
        if not product.images.filter(is_active=True).exists():
            is_primary = True

        img = ProductImage.objects.create(
            product=product,
            image=image_file,
            alt_text=alt_text,
            is_primary=is_primary,
            display_order=display_order,
        )
        return img

    @staticmethod
    def delete_image(product: Product, image_id: str) -> None:
        try:
            img = ProductImage.objects.get(id=image_id, product=product)
        except ProductImage.DoesNotExist:
            raise ResourceNotFound("ProductImage", image_id)

        if img.is_primary and product.images.filter(is_active=True).count() > 1:
            raise BusinessRuleViolation(
                "Cannot delete the primary image. Set another image as primary first."
            )
        img.soft_delete()

    @staticmethod
    def set_primary(product: Product, image_id: str) -> ProductImage:
        try:
            img = ProductImage.objects.get(id=image_id, product=product, is_active=True)
        except ProductImage.DoesNotExist:
            raise ResourceNotFound("ProductImage", image_id)
        img.is_primary = True
        img.save()
        return img


# ─── Inventory Service ─────────────────────────────────────────────────────────

class InventoryService:

    @staticmethod
    @transaction.atomic
    def adjust(product: Product, quantity_change: int, reason: str, notes: str, reference: str, user) -> Product:
        """
        Apply a stock adjustment with full audit trail.
        Prevents stock from going negative.
        """
        new_qty = product.stock_quantity + quantity_change

        if new_qty < 0:
            raise BusinessRuleViolation(
                f"Insufficient stock. Current: {product.stock_quantity}, requested change: {quantity_change}."
            )

        old_qty = product.stock_quantity

        InventoryService.log_change(
            product=product,
            quantity_change=quantity_change,
            reason=reason,
            notes=notes,
            reference=reference,
            created_by=user,
        )

        product.stock_quantity = new_qty
        # Auto-update status
        if new_qty == 0 and product.status == ProductStatus.ACTIVE:
            product.status = ProductStatus.OUT_OF_STOCK
        elif new_qty > 0 and product.status == ProductStatus.OUT_OF_STOCK:
            product.status = ProductStatus.ACTIVE

        product.save(update_fields=["stock_quantity", "status", "updated_at"])

        # Low stock notification
        if 0 < new_qty <= product.low_stock_threshold:
            from apps.notifications.tasks import notify_farmer_low_stock
            notify_farmer_low_stock.delay(
                farmer_id=str(product.farmer.id),
                product_id=str(product.id),
                product_name=product.name,
                remaining=new_qty,
            )

        return product

    @staticmethod
    def log_change(
        product: Product,
        quantity_change: int,
        reason: str,
        notes: str = "",
        reference: str = "",
        created_by=None,
    ) -> InventoryLog:
        before = product.stock_quantity
        after  = before + quantity_change
        return InventoryLog.objects.create(
            product=product,
            quantity_before=before,
            quantity_change=quantity_change,
            quantity_after=after,
            reason=reason,
            notes=notes,
            reference=reference,
            created_by=created_by,
        )

    @staticmethod
    def reserve(product: Product, quantity: int, order_reference: str) -> None:
        """Called when an order is placed — deducts stock."""
        InventoryService.adjust(
            product=product,
            quantity_change=-quantity,
            reason=InventoryLog.ChangeReason.ORDER_PLACED,
            notes=f"Reserved for order {order_reference}",
            reference=order_reference,
            user=None,
        )

    @staticmethod
    def release(product: Product, quantity: int, order_reference: str) -> None:
        """Called when an order is cancelled — restores stock."""
        InventoryService.adjust(
            product=product,
            quantity_change=quantity,
            reason=InventoryLog.ChangeReason.ORDER_CANCELLED,
            notes=f"Released from cancelled order {order_reference}",
            reference=order_reference,
            user=None,
        )
