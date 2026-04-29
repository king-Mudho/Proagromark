"""
apps/customers/services.py
"""

import logging
from django.db import transaction
from apps.core.exceptions import BusinessRuleViolation, ResourceNotFound
from .models import CustomerProfile, WishlistItem, SearchHistory, ProductReview

logger = logging.getLogger("apps.customers")


class CustomerProfileService:

    @staticmethod
    def get_profile(user) -> CustomerProfile:
        try:
            return CustomerProfile.objects.select_related("user").get(user=user)
        except CustomerProfile.DoesNotExist:
            raise ResourceNotFound("CustomerProfile")

    @staticmethod
    def update_profile(customer: CustomerProfile, data: dict) -> CustomerProfile:
        for field, value in data.items():
            setattr(customer, field, value)
        customer.save()
        return customer

    @staticmethod
    def update_order_stats(customer: CustomerProfile) -> None:
        from apps.orders.models import Order
        from django.db.models import Sum, Count
        result = Order.objects.filter(
            customer=customer.user, status="DELIVERED"
        ).aggregate(count=Count("id"), total=Sum("total_amount"))
        customer.total_orders = result["count"] or 0
        customer.total_spent  = result["total"] or 0
        customer.save(update_fields=["total_orders", "total_spent"])


class WishlistService:

    @staticmethod
    def get_wishlist(customer: CustomerProfile):
        return WishlistItem.objects.filter(
            customer=customer, is_active=True
        ).select_related("product__farmer__user", "product__category")

    @staticmethod
    @transaction.atomic
    def toggle(customer: CustomerProfile, product_id: str) -> dict:
        from apps.products.models import Product
        try:
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            raise ResourceNotFound("Product", str(product_id))

        existing = WishlistItem.objects.filter(customer=customer, product=product).first()
        if existing:
            existing.soft_delete()
            return {"action": "removed", "product_id": str(product_id)}
        else:
            WishlistItem.objects.create(customer=customer, product=product)
            return {"action": "added", "product_id": str(product_id)}


class SearchHistoryService:

    @staticmethod
    def record(customer: CustomerProfile, query: str, result_count: int = 0) -> None:
        query = query.strip()
        if not query:
            return
        SearchHistory.objects.create(
            customer=customer, query=query, result_count=result_count
        )
        # Keep only last 20 entries
        ids_to_keep = SearchHistory.objects.filter(
            customer=customer
        ).order_by("-created_at").values_list("id", flat=True)[:20]
        SearchHistory.objects.filter(customer=customer).exclude(id__in=list(ids_to_keep)).delete()

    @staticmethod
    def get_recent(customer: CustomerProfile):
        return SearchHistory.objects.filter(customer=customer).order_by("-created_at")[:10]

    @staticmethod
    def clear(customer: CustomerProfile) -> None:
        SearchHistory.objects.filter(customer=customer).delete()


class ReviewService:

    @staticmethod
    @transaction.atomic
    def create_review(customer_user, data: dict) -> ProductReview:
        from apps.products.models import Product
        from apps.orders.models import Order

        # Verify they purchased this product in this order
        try:
            order = Order.objects.get(id=data["order_id"], customer=customer_user, status="DELIVERED")
        except Order.DoesNotExist:
            raise BusinessRuleViolation("You can only review products from delivered orders.")

        try:
            product = Product.objects.get(id=data["product_id"])
        except Product.DoesNotExist:
            raise ResourceNotFound("Product")

        if not order.items.filter(product=product).exists():
            raise BusinessRuleViolation("This product was not part of the specified order.")

        if ProductReview.objects.filter(
            customer=customer_user, product=product, order=order
        ).exists():
            raise BusinessRuleViolation("You have already reviewed this product for this order.")

        review = ProductReview.objects.create(
            customer=customer_user,
            product=product,
            order=order,
            score=data["score"],
            title=data.get("title", ""),
            body=data.get("body", ""),
            is_verified_purchase=True,
        )

        # Update product rating
        from apps.products.tasks import recalculate_product_rating
        recalculate_product_rating.delay(str(product.id))

        return review
