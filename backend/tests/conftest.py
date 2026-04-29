"""
tests/conftest.py

Master pytest fixture registry.
All shared fixtures live here so every app-level test can import them
without duplication. Fixtures are scoped appropriately:
  - session scope: expensive setup (DB schema)
  - function scope: data fixtures (users, products) — reset between tests
"""

import pytest
from decimal import Decimal
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


# ─── API Clients ──────────────────────────────────────────────────────────────

@pytest.fixture
def api_client():
    """Unauthenticated DRF test client."""
    return APIClient()


@pytest.fixture
def auth_client(db):
    """Factory that returns an authenticated APIClient for any user."""
    def _make(user):
        from rest_framework_simplejwt.tokens import RefreshToken
        client = APIClient()
        refresh = RefreshToken.for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
        return client
    return _make


# ─── Users ────────────────────────────────────────────────────────────────────

@pytest.fixture
def customer_user(db):
    """A verified customer user."""
    return User.objects.create_user(
        email="customer@proagromark.test",
        phone="+263771000001",
        first_name="Alice",
        last_name="Customer",
        role="CUSTOMER",
        is_verified=True,
        password="testpass123",
    )


@pytest.fixture
def farmer_user(db):
    """A verified farmer user."""
    return User.objects.create_user(
        email="farmer@proagromark.test",
        phone="+263771000002",
        first_name="Bob",
        last_name="Farmer",
        role="FARMER",
        is_verified=True,
        password="testpass123",
    )


@pytest.fixture
def driver_user(db):
    """A verified driver user."""
    return User.objects.create_user(
        email="driver@proagromark.test",
        phone="+263771000003",
        first_name="Charlie",
        last_name="Driver",
        role="DRIVER",
        is_verified=True,
        password="testpass123",
    )


@pytest.fixture
def admin_user(db):
    """A platform admin user."""
    return User.objects.create_superuser(
        email="admin@proagromark.test",
        phone="+263771000004",
        first_name="Diana",
        last_name="Admin",
        password="adminpass123",
        role="ADMIN",
    )


# ─── Authenticated Clients ────────────────────────────────────────────────────

@pytest.fixture
def customer_client(customer_user):
    """Authenticated APIClient for the customer user."""
    from rest_framework_simplejwt.tokens import RefreshToken
    client = APIClient()
    refresh = RefreshToken.for_user(customer_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def farmer_client(farmer_user):
    """Authenticated APIClient for the farmer user."""
    from rest_framework_simplejwt.tokens import RefreshToken
    client = APIClient()
    refresh = RefreshToken.for_user(farmer_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def driver_client(driver_user):
    """Authenticated APIClient for the driver user."""
    from rest_framework_simplejwt.tokens import RefreshToken
    client = APIClient()
    refresh = RefreshToken.for_user(driver_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def admin_client(admin_user):
    """Authenticated APIClient for the admin user."""
    from rest_framework_simplejwt.tokens import RefreshToken
    client = APIClient()
    refresh = RefreshToken.for_user(admin_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


# ─── Farmer Profile ───────────────────────────────────────────────────────────

@pytest.fixture
def approved_farmer_profile(farmer_user, db):
    """KYC-approved FarmerProfile for farmer_user."""
    from apps.farmers.models import FarmerProfile
    profile, _ = FarmerProfile.objects.get_or_create(
        user=farmer_user,
        defaults={
            "farm_name":     "Test Farm Zimbabwe",
            "farm_location": "Harare, Zimbabwe",
            "province":      "Harare",
        },
    )
    profile.kyc_status      = "APPROVED"
    profile.is_accepting_orders = True
    profile.save()
    return profile


@pytest.fixture
def pending_farmer_profile(farmer_user, db):
    """Unverified FarmerProfile (KYC pending)."""
    from apps.farmers.models import FarmerProfile
    profile, _ = FarmerProfile.objects.get_or_create(
        user=farmer_user,
        defaults={"farm_name": "Pending Farm"},
    )
    profile.kyc_status = "PENDING"
    profile.save()
    return profile


# ─── Customer Profile ─────────────────────────────────────────────────────────

@pytest.fixture
def customer_profile(customer_user, db):
    """CustomerProfile for customer_user."""
    from apps.customers.models import CustomerProfile
    profile, _ = CustomerProfile.objects.get_or_create(user=customer_user)
    return profile


# ─── Driver Profile ───────────────────────────────────────────────────────────

@pytest.fixture
def driver_profile(driver_user, db):
    """Verified DriverProfile for driver_user."""
    from apps.drivers.models import DriverProfile
    profile, _ = DriverProfile.objects.get_or_create(
        user=driver_user,
        defaults={
            "vehicle_type":         "MOTORCYCLE",
            "vehicle_registration": "ZW1234",
            "is_available":         True,
            "is_online":            True,
            "is_verified":          True,
        },
    )
    return profile


# ─── Products ─────────────────────────────────────────────────────────────────

@pytest.fixture
def product_category(db):
    """A basic product category."""
    from apps.products.models import ProductCategory
    cat, _ = ProductCategory.objects.get_or_create(
        name="Vegetables",
        defaults={"slug": "vegetables", "icon": "🥦"},
    )
    return cat


@pytest.fixture
def active_product(approved_farmer_profile, product_category, db):
    """A published, in-stock product belonging to approved_farmer_profile."""
    from apps.products.models import Product
    return Product.objects.create(
        farmer=approved_farmer_profile,
        category=product_category,
        name="Fresh Tomatoes",
        description="Organically grown tomatoes",
        price=Decimal("5.00"),
        unit="KG",
        stock_quantity=100,
        status="ACTIVE",
    )


@pytest.fixture
def draft_product(approved_farmer_profile, product_category, db):
    """An unpublished (DRAFT) product."""
    from apps.products.models import Product
    return Product.objects.create(
        farmer=approved_farmer_profile,
        category=product_category,
        name="Draft Spinach",
        price=Decimal("3.00"),
        unit="KG",
        stock_quantity=50,
        status="DRAFT",
    )


# ─── Addresses ────────────────────────────────────────────────────────────────

@pytest.fixture
def customer_address(customer_user, db):
    """A default delivery address for customer_user."""
    from apps.accounts.models import UserAddress
    return UserAddress.objects.create(
        user=customer_user,
        label="Home",
        line1="5 Samora Machel Avenue",
        city="Harare",
        province="Harare",
        country="Zimbabwe",
        is_default=True,
    )


# ─── Cart ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def customer_cart(customer_user, db):
    """An empty cart for customer_user (uses correct field name: customer)."""
    from apps.orders.models import Cart
    cart, _ = Cart.all_objects.get_or_create(customer=customer_user)
    return cart


@pytest.fixture
def cart_with_item(customer_cart, active_product, db):
    """Cart pre-loaded with one CartItem."""
    from apps.orders.models import CartItem
    item, _ = CartItem.objects.get_or_create(
        cart=customer_cart,
        product=active_product,
        defaults={"quantity": 2},
    )
    return customer_cart


# ─── Orders ───────────────────────────────────────────────────────────────────

@pytest.fixture
def placed_order(customer_user, approved_farmer_profile, customer_address, active_product, db):
    """A PENDING order (as if customer just checked out)."""
    from apps.orders.models import Order, OrderItem, OrderStatusEvent
    order = Order.objects.create(
        reference="ORD-TEST-001",
        customer=customer_user,
        farmer=approved_farmer_profile,
        delivery_address=customer_address,
        gross_amount=Decimal("10.00"),
        delivery_fee=Decimal("2.00"),
        total_amount=Decimal("12.00"),
        commission_percent=Decimal("10"),
        commission_amount=Decimal("1.00"),
        net_amount=Decimal("9.00"),
        status="PENDING",
    )
    OrderItem.objects.create(
        order=order,
        product=active_product,
        product_name=active_product.name,
        unit=active_product.unit,
        unit_price=active_product.price,
        quantity=2,
        subtotal=Decimal("10.00"),
    )
    OrderStatusEvent.objects.create(
        order=order,
        from_status="",
        to_status="PENDING",
        note="Order placed by customer.",
    )
    return order


@pytest.fixture
def accepted_order(placed_order, db):
    """An ACCEPTED order (farmer confirmed, payment done)."""
    from apps.orders.models import OrderStatus
    from django.utils import timezone
    placed_order.status      = OrderStatus.ACCEPTED
    placed_order.accepted_at = timezone.now()
    placed_order.save()
    return placed_order


# ─── Notifications ────────────────────────────────────────────────────────────

@pytest.fixture
def notification(customer_user, db):
    """An unread in-app notification for customer_user."""
    from apps.notifications.models import Notification, NotificationType
    return Notification.objects.create(
        user=customer_user,
        type=NotificationType.ORDER_PLACED,
        title="Order Placed",
        body="Your order ORD-TEST-001 has been placed.",
    )


# ─── Advisory ─────────────────────────────────────────────────────────────────

@pytest.fixture
def advisory_category(db):
    from apps.advisory.models import AdvisoryCategory
    cat, _ = AdvisoryCategory.objects.get_or_create(
        name="Pest Control",
        defaults={"slug": "pest-control", "icon": "🐛"},
    )
    return cat


@pytest.fixture
def advisory_rule(advisory_category, db):
    from apps.advisory.models import RuleEngineRule
    return RuleEngineRule.objects.create(
        trigger_keywords=["armyworm", "fall armyworm", "maize pest"],
        question_pattern="How do I deal with armyworm?",
        answer=(
            "Fall armyworm attacks maize at the whorl stage. "
            "Apply recommended pesticides early and check leaves for frass."
        ),
        category=advisory_category,
        audience="ALL",
        priority=1,
        confidence=0.95,
    )
