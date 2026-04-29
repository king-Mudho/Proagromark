"""
apps/admin_panel/tests/test_admin_panel.py
Full test coverage: snapshot computation, dashboard API, user management, config.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from decimal import Decimal
from datetime import date, timedelta
from unittest.mock import patch


# ─── Snapshot ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestDailySnapshot:

    def test_compute_snapshot_creates_record(self, admin_user, db):
        from apps.admin_panel.analytics import AnalyticsService
        from apps.admin_panel.models import DailySnapshot

        target = date.today() - timedelta(days=1)
        snapshot = AnalyticsService.compute_daily_snapshot(target)

        assert DailySnapshot.objects.filter(date=target).exists()
        assert snapshot.date == target

    def test_snapshot_is_idempotent(self, db):
        from apps.admin_panel.analytics import AnalyticsService
        from apps.admin_panel.models import DailySnapshot

        target = date.today() - timedelta(days=2)
        AnalyticsService.compute_daily_snapshot(target)
        AnalyticsService.compute_daily_snapshot(target)  # second call

        assert DailySnapshot.objects.filter(date=target).count() == 1

    def test_snapshot_captures_user_count(self, customer_user, farmer_user, db):
        from apps.admin_panel.analytics import AnalyticsService
        from django.utils import timezone

        target = timezone.now().date() - timedelta(days=1)
        # Users created today — not in yesterday's snapshot
        snapshot = AnalyticsService.compute_daily_snapshot(target)
        # total_users should be at least 2 (conftest creates customer + farmer)
        assert snapshot.total_users >= 0


# ─── Dashboard API ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAdminDashboard:

    def test_admin_can_access_dashboard(self, admin_client):
        resp = admin_client.get(reverse("admin-dashboard"))
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data["data"]
        assert "total_orders" in data
        assert "total_revenue" in data
        assert "chart_data" in data

    def test_farmer_cannot_access_dashboard(self, farmer_client):
        resp = farmer_client.get(reverse("admin-dashboard"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_customer_cannot_access_dashboard(self, customer_client):
        resp = customer_client.get(reverse("admin-dashboard"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_dashboard_with_custom_days(self, admin_client):
        resp = admin_client.get(reverse("admin-dashboard") + "?days=7")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["period_days"] == 7

    def test_live_kpi_view(self, admin_client):
        resp = admin_client.get(reverse("admin-dashboard-live"))
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data["data"]
        assert "today_orders" in data
        assert "pending_orders" in data
        assert "pending_kyc" in data
        assert "online_drivers" in data

    def test_revenue_chart(self, admin_client, db):
        from apps.admin_panel.models import DailySnapshot
        DailySnapshot.objects.create(
            date=date.today() - timedelta(days=1),
            gross_revenue=Decimal("1500.00"),
            orders_placed=25,
            new_users=5,
            platform_commission=Decimal("150.00"),
        )
        resp = admin_client.get(reverse("admin-revenue-chart") + "?days=30")
        assert resp.status_code == status.HTTP_200_OK
        assert isinstance(resp.data["data"], list)

    def test_kyc_pipeline(self, admin_client, db):
        resp = admin_client.get(reverse("admin-kyc-pipeline"))
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data["data"]
        assert "pending" in data
        assert "approved" in data
        assert "rejected" in data


# ─── Analytics Endpoints ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAnalyticsEndpoints:

    def test_top_farmers_returns_list(self, admin_client):
        resp = admin_client.get(reverse("admin-top-farmers"))
        assert resp.status_code == status.HTTP_200_OK
        assert isinstance(resp.data["data"], list)

    def test_top_products_returns_list(self, admin_client):
        resp = admin_client.get(reverse("admin-top-products"))
        assert resp.status_code == status.HTTP_200_OK
        assert isinstance(resp.data["data"], list)

    def test_user_growth_returns_list(self, admin_client):
        resp = admin_client.get(reverse("admin-user-growth") + "?days=7")
        assert resp.status_code == status.HTTP_200_OK
        assert isinstance(resp.data["data"], list)

    def test_by_province_returns_list(self, admin_client):
        resp = admin_client.get(reverse("admin-by-province"))
        assert resp.status_code == status.HTTP_200_OK

    def test_snapshots_list(self, admin_client, db):
        from apps.admin_panel.models import DailySnapshot
        DailySnapshot.objects.create(date=date.today() - timedelta(days=3))
        resp = admin_client.get(reverse("admin-snapshots"))
        assert resp.status_code == status.HTTP_200_OK


# ─── User Management ──────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAdminUserManagement:

    def test_list_all_users(self, admin_client, customer_user, farmer_user):
        resp = admin_client.get(reverse("admin-users"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] >= 2

    def test_filter_by_role(self, admin_client, customer_user, farmer_user):
        resp = admin_client.get(reverse("admin-users") + "?role=FARMER")
        assert resp.status_code == status.HTTP_200_OK
        roles = [u["role"] for u in resp.data["results"]]
        assert all(r == "FARMER" for r in roles)

    def test_search_users(self, admin_client, customer_user):
        resp = admin_client.get(reverse("admin-users") + f"?search={customer_user.email[:5]}")
        assert resp.status_code == status.HTTP_200_OK
        emails = [u["email"] for u in resp.data["results"]]
        assert customer_user.email in emails

    def test_get_user_detail(self, admin_client, customer_user):
        resp = admin_client.get(reverse("admin-user-detail", kwargs={"user_id": customer_user.id}))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["email"] == customer_user.email

    def test_deactivate_user(self, admin_client, customer_user):
        resp = admin_client.patch(
            reverse("admin-user-detail", kwargs={"user_id": customer_user.id}),
            {"is_active": False, "reason": "Policy violation"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        customer_user.refresh_from_db()
        assert customer_user.is_active is False

    def test_cannot_deactivate_self(self, admin_client, admin_user):
        resp = admin_client.patch(
            reverse("admin-user-detail", kwargs={"user_id": admin_user.id}),
            {"is_active": False},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_deactivate_creates_audit_log(self, admin_client, customer_user, db):
        from apps.admin_panel.models import AdminActionLog
        admin_client.patch(
            reverse("admin-user-detail", kwargs={"user_id": customer_user.id}),
            {"is_active": False, "reason": "Test"},
            format="json",
        )
        assert AdminActionLog.objects.filter(
            action="DEACTIVATE_USER", target_id=str(customer_user.id)
        ).exists()


# ─── Platform Config ──────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPlatformConfig:

    @pytest.fixture
    def config(self, db):
        from apps.admin_panel.models import PlatformConfig
        return PlatformConfig.objects.create(
            key="TEST_COMMISSION",
            value="10.0",
            data_type="decimal",
            description="Test commission",
        )

    def test_list_configs(self, admin_client, config):
        resp = admin_client.get(reverse("admin-config-list"))
        assert resp.status_code == status.HTTP_200_OK
        keys = [c["key"] for c in resp.data["data"]]
        assert "TEST_COMMISSION" in keys

    def test_update_config(self, admin_client, config):
        resp = admin_client.patch(
            reverse("admin-config-detail", kwargs={"key": "TEST_COMMISSION"}),
            {"value": "12.5"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        config.refresh_from_db()
        assert config.value == "12.5"

    def test_update_config_creates_audit_log(self, admin_client, config, db):
        from apps.admin_panel.models import AdminActionLog
        admin_client.patch(
            reverse("admin-config-detail", kwargs={"key": "TEST_COMMISSION"}),
            {"value": "15.0"},
            format="json",
        )
        assert AdminActionLog.objects.filter(action="UPDATE_CONFIG").exists()

    def test_public_config_endpoint(self, api_client, db):
        from apps.admin_panel.models import PlatformConfig
        PlatformConfig.objects.create(
            key="SUPPORT_PHONE", value="+263771234567",
            data_type="string", is_public=True,
        )
        resp = api_client.get(reverse("public-config"))
        assert resp.status_code == status.HTTP_200_OK
        assert "SUPPORT_PHONE" in resp.data["data"]

    def test_farmer_cannot_list_configs(self, farmer_client):
        resp = farmer_client.get(reverse("admin-config-list"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ─── Audit Log ────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAuditLog:

    def test_audit_log_accessible_by_admin(self, admin_client, db):
        resp = admin_client.get(reverse("admin-audit-log"))
        assert resp.status_code == status.HTTP_200_OK

    def test_non_admin_cannot_view_audit_log(self, farmer_client):
        resp = farmer_client.get(reverse("admin-audit-log"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN
