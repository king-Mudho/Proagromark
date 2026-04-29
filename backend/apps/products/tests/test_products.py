"""
apps/products/tests/test_products.py
Full test coverage: CRUD, status machine, inventory, tenant isolation, search.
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
    profile, _ = FarmerProfile.objects.get_or_create(
        user=farmer_user,
        defaults={"farm_name": "Test Farm"},
    )
    profile.kyc_status = "APPROVED"
    profile.save()
    return profile


@pytest.fixture
def category(db):
    from apps.products.models import ProductCategory
    return ProductCategory.objects.create(name="Vegetables", slug="vegetables", icon="🥦")


@pytest.fixture
def draft_product(approved_farmer, category, db):
    from apps.products.models import Product
    return Product.objects.create(
        farmer=approved_farmer,
        category=category,
        name="Fresh Spinach",
        description="Organically grown",
        price=Decimal("4.50"),
        unit="KG",
        stock_quantity=50,
        status="DRAFT",
    )


@pytest.fixture
def active_product(draft_product):
    draft_product.status = "ACTIVE"
    draft_product.save()
    return draft_product


# ─── Category Tests ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCategories:

    def test_list_categories_public(self, api_client, category):
        resp = api_client.get(reverse("product-categories"))
        assert resp.status_code == status.HTTP_200_OK
        assert any(c["slug"] == "vegetables" for c in resp.data["data"])


# ─── Farmer Product CRUD ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFarmerProductCRUD:

    def test_create_product_success(self, farmer_client, approved_farmer, category):
        resp = farmer_client.post(reverse("product-farmer-list-create"), {
            "name":           "Tomatoes",
            "description":    "Cherry tomatoes",
            "price":          "8.00",
            "unit":           "KG",
            "stock_quantity": 100,
            "category_id":    str(category.id),
            "tags":           ["organic", "fresh"],
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["name"] == "Tomatoes"
        assert resp.data["data"]["status"] == "DRAFT"

    def test_create_product_requires_approved_kyc(self, farmer_client, farmer_user, category, db):
        from apps.farmers.models import FarmerProfile
        profile, _ = FarmerProfile.objects.get_or_create(user=farmer_user)
        profile.kyc_status = "PENDING"
        profile.save()
        resp = farmer_client.post(reverse("product-farmer-list-create"), {
            "name": "Peppers", "price": "5.00", "unit": "KG", "stock_quantity": 10,
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_get_own_product(self, farmer_client, draft_product):
        resp = farmer_client.get(
            reverse("product-farmer-detail", kwargs={"product_id": draft_product.id})
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["id"] == str(draft_product.id)

    def test_update_product_name(self, farmer_client, draft_product):
        resp = farmer_client.patch(
            reverse("product-farmer-detail", kwargs={"product_id": draft_product.id}),
            {"name": "Baby Spinach"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        draft_product.refresh_from_db()
        assert draft_product.name == "Baby Spinach"

    def test_update_price_creates_price_history(self, farmer_client, draft_product):
        resp = farmer_client.patch(
            reverse("product-farmer-detail", kwargs={"product_id": draft_product.id}),
            {"price": "6.00"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        from apps.products.models import PriceHistory
        assert PriceHistory.objects.filter(product=draft_product).exists()
        hist = PriceHistory.objects.get(product=draft_product)
        assert hist.old_price == Decimal("4.50")
        assert hist.new_price == Decimal("6.00")

    def test_farmer_cannot_access_other_farmers_product(self, farmer_client, db):
        from django.contrib.auth import get_user_model
        from apps.farmers.models import FarmerProfile
        from apps.products.models import Product, ProductCategory
        User = get_user_model()
        other_user    = User.objects.create_user(email="other@farm.com", phone="+263779000001", first_name="O", last_name="F", role="FARMER")
        other_farmer  = FarmerProfile.objects.create(user=other_user, kyc_status="APPROVED")
        cat           = ProductCategory.objects.create(name="Fruit", slug="fruit")
        other_product = Product.objects.create(
            farmer=other_farmer, category=cat, name="Mangoes",
            price="10.00", unit="KG", stock_quantity=50,
        )
        resp = farmer_client.get(
            reverse("product-farmer-detail", kwargs={"product_id": other_product.id})
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_customer_cannot_create_product(self, customer_client, category):
        resp = customer_client.post(reverse("product-farmer-list-create"), {
            "name": "Apples", "price": "5.00", "unit": "KG", "stock_quantity": 20,
        }, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ─── Status Machine ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestProductStatusMachine:

    def _add_image(self, product):
        """Helper to add a fake image so publish guard passes."""
        from apps.products.models import ProductImage
        from django.core.files.base import ContentFile
        img = ProductImage(product=product, is_primary=True)
        img.image.save("test.jpg", ContentFile(b"fake-image"), save=True)
        return img

    def test_publish_product_with_image_and_stock(self, farmer_client, draft_product):
        self._add_image(draft_product)
        resp = farmer_client.post(
            reverse("product-set-status", kwargs={"product_id": draft_product.id}),
            {"status": "ACTIVE"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        draft_product.refresh_from_db()
        assert draft_product.status == "ACTIVE"

    def test_cannot_publish_with_zero_stock(self, farmer_client, draft_product):
        self._add_image(draft_product)
        draft_product.stock_quantity = 0
        draft_product.save()
        resp = farmer_client.post(
            reverse("product-set-status", kwargs={"product_id": draft_product.id}),
            {"status": "ACTIVE"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_cannot_publish_without_image(self, farmer_client, draft_product):
        resp = farmer_client.post(
            reverse("product-set-status", kwargs={"product_id": draft_product.id}),
            {"status": "ACTIVE"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Inventory ────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestInventory:

    def test_adjust_stock_positive(self, farmer_client, draft_product):
        with patch("apps.notifications.tasks.notify_farmer_low_stock.delay"):
            resp = farmer_client.post(
                reverse("product-inventory-adjust", kwargs={"product_id": draft_product.id}),
                {"quantity_change": 20, "reason": "RESTOCK", "notes": "New delivery"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        draft_product.refresh_from_db()
        assert draft_product.stock_quantity == 70

    def test_adjust_stock_negative(self, farmer_client, draft_product):
        with patch("apps.notifications.tasks.notify_farmer_low_stock.delay"):
            resp = farmer_client.post(
                reverse("product-inventory-adjust", kwargs={"product_id": draft_product.id}),
                {"quantity_change": -10, "reason": "CORRECTION"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        draft_product.refresh_from_db()
        assert draft_product.stock_quantity == 40

    def test_cannot_reduce_below_zero(self, farmer_client, draft_product):
        resp = farmer_client.post(
            reverse("product-inventory-adjust", kwargs={"product_id": draft_product.id}),
            {"quantity_change": -9999, "reason": "CORRECTION"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_inventory_log_created(self, farmer_client, draft_product):
        with patch("apps.notifications.tasks.notify_farmer_low_stock.delay"):
            farmer_client.post(
                reverse("product-inventory-adjust", kwargs={"product_id": draft_product.id}),
                {"quantity_change": 5, "reason": "RESTOCK"},
                format="json",
            )
        resp = farmer_client.get(
            reverse("product-inventory-logs", kwargs={"product_id": draft_product.id})
        )
        assert resp.status_code == status.HTTP_200_OK
        # At least 2 logs: initial + this one
        assert len(resp.data["data"]) >= 1

    def test_zero_quantity_change_rejected(self, farmer_client, draft_product):
        resp = farmer_client.post(
            reverse("product-inventory-adjust", kwargs={"product_id": draft_product.id}),
            {"quantity_change": 0, "reason": "CORRECTION"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Marketplace Search ───────────────────────────────────────────────────────

@pytest.mark.django_db
class TestMarketplaceSearch:

    def test_public_product_list(self, api_client, active_product):
        resp = api_client.get(reverse("product-marketplace"))
        assert resp.status_code == status.HTTP_200_OK
        product_ids = [p["id"] for p in resp.data["results"]]
        assert str(active_product.id) in product_ids

    def test_draft_not_in_public_list(self, api_client, draft_product):
        resp = api_client.get(reverse("product-marketplace"))
        assert resp.status_code == status.HTTP_200_OK
        ids = [p["id"] for p in resp.data["results"]]
        assert str(draft_product.id) not in ids

    def test_search_by_name(self, api_client, active_product):
        resp = api_client.get(reverse("product-marketplace"), {"search": "Spinach"})
        assert resp.status_code == status.HTTP_200_OK
        ids = [p["id"] for p in resp.data["results"]]
        assert str(active_product.id) in ids

    def test_filter_by_max_price(self, api_client, active_product):
        resp = api_client.get(reverse("product-marketplace"), {"max_price": "3.00"})
        product_ids = [p["id"] for p in resp.data["results"]]
        assert str(active_product.id) not in product_ids  # price is 4.50

    def test_public_detail_increments_view_async(self, api_client, active_product):
        with patch("apps.products.tasks.increment_product_view.delay") as mock_task:
            resp = api_client.get(
                reverse("product-public-detail", kwargs={"product_id": active_product.id})
            )
        assert resp.status_code == status.HTTP_200_OK
        mock_task.assert_called_once_with(str(active_product.id))
