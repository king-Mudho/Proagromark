"""
apps/farmers/models.py
FarmerProfile with KYC workflow, bank payout details, stats, and ratings.
Strict tenant isolation: every queryset is scoped by farmer.
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

from apps.core.models import BaseModel, ActiveManager


# ─── KYC Status ───────────────────────────────────────────────────────────────

class KYCStatus(models.TextChoices):
    PENDING  = "PENDING",  "Pending Review"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


# ─── Farmer Profile ───────────────────────────────────────────────────────────

class FarmerProfile(BaseModel):
    """
    One-to-one with accounts.User (role=FARMER).
    All product/order data is scoped through this profile.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="farmer_profile",
    )

    # Farm identity
    farm_name        = models.CharField(max_length=200, blank=True, default="")
    farm_description = models.TextField(blank=True, default="")
    farm_location    = models.CharField(max_length=255, blank=True, default="")
    province         = models.CharField(max_length=100, blank=True, default="")
    farm_size_hectares = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    farm_image       = models.ImageField(upload_to="farms/", null=True, blank=True)

    # KYC
    kyc_status            = models.CharField(
        max_length=20, choices=KYCStatus.choices,
        default=KYCStatus.PENDING, db_index=True
    )
    kyc_submitted_at      = models.DateTimeField(null=True, blank=True)
    kyc_reviewed_at       = models.DateTimeField(null=True, blank=True)
    kyc_reviewed_by       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="kyc_reviews",
    )
    kyc_rejection_reason  = models.TextField(blank=True, default="")

    # ID Documents (S3 URLs via Django-storages)
    id_document          = models.FileField(upload_to="kyc/ids/", null=True, blank=True)
    id_document_type     = models.CharField(
        max_length=30,
        choices=[
            ("NATIONAL_ID", "National ID"),
            ("PASSPORT",    "Passport"),
            ("DRIVERS_LICENSE", "Driver's License"),
        ],
        blank=True, default="",
    )
    business_registration = models.FileField(upload_to="kyc/business/", null=True, blank=True)

    # Performance stats (updated by signals/tasks, not on-the-fly)
    total_products  = models.PositiveIntegerField(default=0)
    total_orders    = models.PositiveIntegerField(default=0)
    total_sales_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    rating          = models.DecimalField(
        max_digits=3, decimal_places=2, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    rating_count    = models.PositiveIntegerField(default=0)

    # Availability
    is_accepting_orders = models.BooleanField(default=True, db_index=True)

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "farmers_profile"
        verbose_name = "Farmer Profile"

    def __str__(self):
        return f"{self.farm_name or self.user.full_name} [{self.kyc_status}]"

    @property
    def is_approved(self) -> bool:
        return self.kyc_status == KYCStatus.APPROVED

    @property
    def display_name(self) -> str:
        return self.farm_name or self.user.full_name


# ─── Farmer Bank Details ──────────────────────────────────────────────────────

class FarmerBankDetails(BaseModel):
    """
    Payout bank account for the farmer.
    One active record per farmer at a time.
    Encrypted at rest via field-level encryption (implemented in services).
    """

    farmer       = models.OneToOneField(
        FarmerProfile, on_delete=models.CASCADE, related_name="bank_details"
    )
    bank_name    = models.CharField(max_length=100)
    account_name = models.CharField(max_length=200)
    account_number = models.CharField(max_length=30)  # stored encrypted
    branch_code  = models.CharField(max_length=20, blank=True)

    # Mobile money alternatives
    ecocash_number = models.CharField(max_length=20, blank=True)
    onemoney_number = models.CharField(max_length=20, blank=True)

    is_verified  = models.BooleanField(default=False)

    class Meta:
        db_table = "farmers_bank_details"

    def __str__(self):
        return f"{self.farmer.display_name} — {self.bank_name}"


# ─── Farmer Rating ────────────────────────────────────────────────────────────

class FarmerRating(BaseModel):
    """
    Per-order rating left by a customer.
    One rating per order per customer.
    """

    farmer   = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE, related_name="ratings")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="given_ratings")
    order    = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="farmer_rating")
    score    = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review   = models.TextField(blank=True, default="")

    class Meta:
        db_table = "farmers_rating"
        constraints = [
            models.UniqueConstraint(
                fields=["farmer", "customer", "order"],
                name="unique_rating_per_order",
            )
        ]

    def __str__(self):
        return f"Rating {self.score}/5 for {self.farmer.display_name}"


# ─── Farmer Payout Record ─────────────────────────────────────────────────────

class FarmerPayout(BaseModel):
    """
    Tracks each payout disbursement to a farmer.
    Created by admin or automated task.
    """

    class PayoutStatus(models.TextChoices):
        PENDING    = "PENDING",    "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED  = "COMPLETED",  "Completed"
        FAILED     = "FAILED",     "Failed"

    farmer          = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE, related_name="payouts")
    amount          = models.DecimalField(max_digits=12, decimal_places=2)
    commission_deducted = models.DecimalField(max_digits=10, decimal_places=2)
    net_amount      = models.DecimalField(max_digits=12, decimal_places=2)
    status          = models.CharField(max_length=20, choices=PayoutStatus.choices, default=PayoutStatus.PENDING, db_index=True)
    reference       = models.CharField(max_length=50, unique=True)
    period_start    = models.DateField()
    period_end      = models.DateField()
    notes           = models.TextField(blank=True, default="")
    processed_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="processed_payouts"
    )
    processed_at    = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "farmers_payout"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payout {self.reference} — ${self.net_amount} [{self.status}]"
