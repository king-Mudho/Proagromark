"""
conftest.py — Shared pytest fixtures for the entire backend test suite.
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user(db):
    def _make_user(role="CUSTOMER", **kwargs):
        defaults = {
            "email": f"user_{role.lower()}@test.com",
            "phone": "+263771234567",
            "first_name": "Test",
            "last_name": "User",
            "role": role,
            "is_verified": True,
        }
        defaults.update(kwargs)
        user = User.objects.create_user(
            password="TestPass123!",
            **defaults,
        )
        return user
    return _make_user


@pytest.fixture
def customer_user(make_user):
    return make_user(role="CUSTOMER", email="customer@test.com")


@pytest.fixture
def farmer_user(make_user):
    return make_user(role="FARMER", email="farmer@test.com")


@pytest.fixture
def driver_user(make_user):
    return make_user(role="DRIVER", email="driver@test.com")


@pytest.fixture
def admin_user(make_user):
    return make_user(role="ADMIN", email="admin@test.com", is_staff=True)


@pytest.fixture
def auth_client(api_client):
    """Returns a factory that creates an authenticated API client for a given user."""
    def _auth_client(user):
        refresh = RefreshToken.for_user(user)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
        return api_client
    return _auth_client


@pytest.fixture
def customer_client(customer_user, auth_client):
    return auth_client(customer_user)


@pytest.fixture
def farmer_client(farmer_user, auth_client):
    return auth_client(farmer_user)


@pytest.fixture
def driver_client(driver_user, auth_client):
    return auth_client(driver_user)


@pytest.fixture
def admin_client(admin_user, auth_client):
    return auth_client(admin_user)
