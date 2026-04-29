"""
apps/farmers/tests/test_farmers.py
Full test coverage: profile, KYC submission, KYC review, bank details, dashboard.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from unittest.mock import patch
from decimal import Decimal


@pytest.fixture
def farmer_profile(farmer_user, db):
    from apps.farmers.models import FarmerProfile
    profile, _ = FarmerProfile.objects.get_or_create(
        user=farmer_user,
        defaults={"farm_name": "Green Valley Farm", "farm_location": "Harare"},
    )
    return profile


@pytest.fixture
def approved_farmer_profile(farmer_profile):
    from apps.farmers.models import KYCStatus
    farmer_profile.kyc_status = KYCStatus.APPROVED
    farmer_profile.save()
    return farmer_profile


# ─── Profile ──────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFarmerProfile:

    def test_get_own_profile(self, farmer_client, farmer_profile):
        resp = farmer_client.get(reverse("farmer-profile"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["farm_name"] == "Green Valley Farm"

    def test_update_profile(self, farmer_client, farmer_profile):
        resp = farmer_client.patch(reverse("farmer-profile"), {
            "farm_name":        "Updated Valley Farm",
            "farm_description": "Premium organic produce",
            "province":         "Mashonaland East",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        farmer_profile.refresh_from_db()
        assert farmer_profile.farm_name == "Updated Valley Farm"

    def test_customer_cannot_access_farmer_profile(self, customer_client):
        resp = customer_client.get(reverse("farmer-profile"))
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_cannot_access_farmer_profile(self, api_client):
        resp = api_client.get(reverse("farmer-profile"))
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_public_farmer_list_shows_only_approved(self, api_client, farmer_profile, approved_farmer_profile):
        resp = api_client.get(reverse("farmer-list"))
        assert resp.status_code == status.HTTP_200_OK
        farmer_ids = [f["id"] for f in resp.data["results"]]
        assert str(approved_farmer_profile.id) in farmer_ids
        # Unapproved farmer should NOT appear
        from apps.farmers.models import FarmerProfile, KYCStatus
        pending = FarmerProfile.objects.filter(kyc_status=KYCStatus.PENDING)
        for p in pending:
            assert str(p.id) not in farmer_ids

    def test_public_farmer_detail(self, api_client, approved_farmer_profile):
        resp = api_client.get(reverse("farmer-public-detail", kwargs={"farmer_id": approved_farmer_profile.id}))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["id"] == str(approved_farmer_profile.id)


# ─── Dashboard ────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFarmerDashboard:

    def test_dashboard_returns_stats(self, farmer_client, farmer_profile):
        resp = farmer_client.get(reverse("farmer-dashboard"))
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data["data"]
        assert "total_products" in data
        assert "total_orders" in data
        assert "kyc_status" in data
        assert data["kyc_status"] == "PENDING"

    def test_dashboard_unauthenticated(self, api_client):
        resp = api_client.get(reverse("farmer-dashboard"))
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ─── KYC ──────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestKYC:

    def test_kyc_status_pending_by_default(self, farmer_client, farmer_profile):
        resp = farmer_client.get(reverse("farmer-kyc-status"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["kyc_status"] == "PENDING"

    def test_submit_kyc_success(self, farmer_client, farmer_profile):
        import io
        fake_pdf = io.BytesIO(b"%PDF-1.4 fake content")
        fake_pdf.name = "id.pdf"

        with patch("apps.notifications.tasks.notify_admin_kyc_submission.delay"):
            resp = farmer_client.post(
                reverse("farmer-kyc-submit"),
                {
                    "id_document_type": "NATIONAL_ID",
                    "id_document": fake_pdf,
                },
                format="multipart",
            )
        assert resp.status_code == status.HTTP_200_OK

    def test_submit_kyc_already_approved(self, farmer_client, approved_farmer_profile):
        import io
        fake_pdf = io.BytesIO(b"%PDF-1.4 fake")
        fake_pdf.name = "id.pdf"
        with patch("apps.notifications.tasks.notify_admin_kyc_submission.delay"):
            resp = farmer_client.post(
                reverse("farmer-kyc-submit"),
                {"id_document_type": "NATIONAL_ID", "id_document": fake_pdf},
                format="multipart",
            )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_admin_can_approve_kyc(self, admin_client, farmer_profile):
        farmer_profile.kyc_status = "PENDING"
        farmer_profile.kyc_submitted_at = __import__("django.utils.timezone", fromlist=["timezone"]).timezone.now()
        farmer_profile.save()

        with patch("apps.notifications.tasks.notify_farmer_kyc_result.delay"):
            resp = admin_client.post(
                reverse("farmer-kyc-review", kwargs={"farmer_id": farmer_profile.id}),
                {"action": "APPROVE"},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        farmer_profile.refresh_from_db()
        assert farmer_profile.kyc_status == "APPROVED"

    def test_admin_can_reject_kyc_with_reason(self, admin_client, farmer_profile):
        farmer_profile.kyc_status = "PENDING"
        farmer_profile.save()

        with patch("apps.notifications.tasks.notify_farmer_kyc_result.delay"):
            resp = admin_client.post(
                reverse("farmer-kyc-review", kwargs={"farmer_id": farmer_profile.id}),
                {"action": "REJECT", "rejection_reason": "ID document is blurry."},
                format="json",
            )
        assert resp.status_code == status.HTTP_200_OK
        farmer_profile.refresh_from_db()
        assert farmer_profile.kyc_status == "REJECTED"
        assert "blurry" in farmer_profile.kyc_rejection_reason

    def test_reject_without_reason_fails(self, admin_client, farmer_profile):
        farmer_profile.kyc_status = "PENDING"
        farmer_profile.save()
        resp = admin_client.post(
            reverse("farmer-kyc-review", kwargs={"farmer_id": farmer_profile.id}),
            {"action": "REJECT"},
            format="json",
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_farmer_cannot_review_kyc(self, farmer_client, farmer_profile):
        resp = farmer_client.post(
            reverse("farmer-kyc-review", kwargs={"farmer_id": farmer_profile.id}),
            {"action": "APPROVE"},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ─── Bank Details ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestBankDetails:

    def test_get_bank_details_empty(self, farmer_client, farmer_profile):
        resp = farmer_client.get(reverse("farmer-bank-details"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"] is None

    def test_create_bank_details(self, farmer_client, farmer_profile):
        resp = farmer_client.put(reverse("farmer-bank-details"), {
            "bank_name":      "CBZ Bank",
            "account_name":   "Green Valley Farm",
            "account_number": "1234567890",
            "branch_code":    "001",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["bank_name"] == "CBZ Bank"

    def test_update_bank_details_clears_verified_flag(self, farmer_client, farmer_profile):
        from apps.farmers.models import FarmerBankDetails
        details = FarmerBankDetails.objects.create(
            farmer=farmer_profile,
            bank_name="Old Bank",
            account_name="Test",
            account_number="0987654321",
            is_verified=True,
        )
        resp = farmer_client.put(reverse("farmer-bank-details"), {
            "bank_name":      "New Bank",
            "account_name":   "Updated Name",
            "account_number": "1122334455",
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        details.refresh_from_db()
        assert details.is_verified is False

    def test_invalid_account_number_rejected(self, farmer_client, farmer_profile):
        resp = farmer_client.put(reverse("farmer-bank-details"), {
            "bank_name":      "CBZ",
            "account_name":   "Test",
            "account_number": "ABC123",  # not digits
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
