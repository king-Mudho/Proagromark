"""
apps/customers/tests/test_customers.py
"""

import pytest
from django.urls import reverse
from rest_framework import status


@pytest.fixture
def customer_profile(customer_user, db):
    from apps.customers.models import CustomerProfile
    profile, _ = CustomerProfile.objects.get_or_create(user=customer_user)
    return profile


@pytest.mark.django_db
class TestCustomerProfile:

    def test_get_own_profile(self, customer_client, customer_profile):
        resp = customer_client.get(reverse("customer-profile"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["user"]["id"] == str(customer_profile.user.id)

    def test_update_preferences(self, customer_client, customer_profile):
        resp = customer_client.patch(reverse("customer-profile"), {
            "preferred_province":    "Harare",
            "preferred_categories":  ["vegetables", "fruit"],
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        customer_profile.refresh_from_db()
        assert customer_profile.preferred_province == "Harare"

    def test_farmer_cannot_access_customer_profile(self, farmer_client):
        resp = farmer_client.get(reverse("customer-profile"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestWishlist:

    def test_empty_wishlist(self, customer_client, customer_profile):
        resp = customer_client.get(reverse("customer-wishlist"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"] == []

    def test_add_to_wishlist(self, customer_client, customer_profile, db):
        from apps.products.models import Product, ProductCategory
        from apps.farmers.models import FarmerProfile
        from django.contrib.auth import get_user_model
        User = get_user_model()

        farmer_user = User.objects.create_user(
            email="wishlist_farmer@test.com", phone="+263775000001",
            first_name="W", last_name="F", role="FARMER",
        )
        farmer = FarmerProfile.objects.create(user=farmer_user, kyc_status="APPROVED")
        cat    = ProductCategory.objects.create(name="Vegetables", slug="vegetables")
        product = Product.objects.create(
            farmer=farmer, category=cat, name="Tomatoes",
            price="5.00", unit="KG", stock_quantity=100,
        )

        resp = customer_client.post(reverse("customer-wishlist"), {
            "product_id": str(product.id)
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["action"] == "added"

        # Toggle again removes it
        resp2 = customer_client.post(reverse("customer-wishlist"), {
            "product_id": str(product.id)
        }, format="json")
        assert resp2.data["data"]["action"] == "removed"


@pytest.mark.django_db
class TestSearchHistory:

    def test_get_empty_search_history(self, customer_client, customer_profile):
        resp = customer_client.get(reverse("customer-search-history"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"] == []

    def test_clear_search_history(self, customer_client, customer_profile):
        from apps.customers.models import SearchHistory
        SearchHistory.objects.create(customer=customer_profile, query="tomatoes")
        SearchHistory.objects.create(customer=customer_profile, query="maize")

        resp = customer_client.delete(reverse("customer-search-history"))
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert SearchHistory.objects.filter(customer=customer_profile).count() == 0
