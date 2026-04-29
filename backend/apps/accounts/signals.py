"""
apps/accounts/signals.py
Post-registration hooks:
- Auto-create role-specific profile (FarmerProfile, CustomerProfile, DriverProfile)
- Emit audit log on role-sensitive events
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.db import transaction

User = get_user_model()


@receiver(post_save, sender=User)
def create_role_profile(sender, instance: User, created: bool, **kwargs):
    """
    When a new User is created, auto-create the corresponding role profile.
    Uses on_commit to ensure the profile is created after the transaction commits.
    """
    if not created:
        return

    def _create_profile():
        if instance.role == "FARMER":
            from apps.farmers.models import FarmerProfile
            FarmerProfile.objects.get_or_create(user=instance)

        elif instance.role == "CUSTOMER":
            from apps.customers.models import CustomerProfile
            CustomerProfile.objects.get_or_create(user=instance)

        elif instance.role == "DRIVER":
            from apps.drivers.models import DriverProfile
            DriverProfile.objects.get_or_create(user=instance)

    transaction.on_commit(_create_profile)


@receiver(post_save, sender=User)
def log_user_creation(sender, instance: User, created: bool, **kwargs):
    """Audit log entry for new user registrations."""
    if not created:
        return

    def _log():
        from apps.core.models import AuditLog
        AuditLog.objects.create(
            user_id=instance.id,
            action=AuditLog.Action.CREATE,
            model_name="User",
            object_id=str(instance.id),
            after_data={
                "email": instance.email,
                "role":  instance.role,
                "phone": str(instance.phone),
            },
        )

    transaction.on_commit(_log)
