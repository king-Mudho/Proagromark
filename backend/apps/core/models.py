"""
apps/core/models.py — Abstract base models for all Proagromark models.
Every domain model MUST inherit from BaseModel.
"""

import uuid
from django.db import models
from django.utils import timezone


class BaseModel(models.Model):
    """
    Abstract base for all models.
    Provides UUID pk, created_at, updated_at, soft-delete, is_active.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def soft_delete(self):
        """Soft-delete: marks deleted_at, sets is_active=False."""
        self.deleted_at = timezone.now()
        self.is_active = False
        self.save(update_fields=["deleted_at", "is_active", "updated_at"])

    def restore(self):
        """Restore soft-deleted record."""
        self.deleted_at = None
        self.is_active = True
        self.save(update_fields=["deleted_at", "is_active", "updated_at"])

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class ActiveManager(models.Manager):
    """Default manager that excludes soft-deleted records."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True, is_active=True)


class AuditLog(BaseModel):
    """
    System-wide audit trail for critical actions.
    Immutable — no soft delete.
    """

    class Action(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        DELETE = "DELETE", "Delete"
        LOGIN = "LOGIN", "Login"
        LOGOUT = "LOGOUT", "Logout"
        PAYMENT = "PAYMENT", "Payment"
        STATUS_CHANGE = "STATUS_CHANGE", "Status Change"
        KYC = "KYC", "KYC Action"

    user_id = models.UUIDField(null=True, blank=True, db_index=True)
    action = models.CharField(max_length=30, choices=Action.choices, db_index=True)
    model_name = models.CharField(max_length=100, db_index=True)
    object_id = models.CharField(max_length=36, null=True, blank=True, db_index=True)
    before_data = models.JSONField(null=True, blank=True)
    after_data = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=36, blank=True)
    metadata = models.JSONField(default=dict)

    class Meta:
        db_table = "core_audit_log"
        indexes = [
            models.Index(fields=["user_id", "action", "created_at"]),
            models.Index(fields=["model_name", "object_id"]),
        ]
