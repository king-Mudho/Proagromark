"""
apps/core/permissions.py — Role-based permission classes.
Used across all apps to enforce user role boundaries.
"""

from rest_framework.permissions import BasePermission


class IsFarmer(BasePermission):
    """Allows access only to authenticated users with FARMER role."""

    message = "This action is restricted to verified farmers."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "FARMER"
        )


class IsCustomer(BasePermission):
    """Allows access only to authenticated CUSTOMER users."""

    message = "This action is restricted to customers."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "CUSTOMER"
        )


class IsDriver(BasePermission):
    """Allows access only to authenticated DRIVER users."""

    message = "This action is restricted to drivers."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "DRIVER"
        )


class IsAdminUser(BasePermission):
    """Allows access only to ADMIN users."""

    message = "This action requires admin privileges."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "ADMIN"
        )


class IsFarmerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ("FARMER", "ADMIN")
        )


class IsOwnerOrAdmin(BasePermission):
    """
    Object-level permission.
    The object must have a `user` or `farmer` or `customer` FK pointing to request.user.
    """

    def has_object_permission(self, request, view, obj):
        if request.user.role == "ADMIN":
            return True
        owner = getattr(obj, "user", None) or getattr(obj, "farmer", None) or getattr(obj, "customer", None)
        if owner is None:
            return False
        return str(owner.id) == str(request.user.id) or str(getattr(owner, "user_id", "")) == str(request.user.id)


class IsApprovedFarmer(BasePermission):
    """Farmer must be KYC-approved to perform this action."""

    message = "Your farmer account must be approved before performing this action."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and request.user.role == "FARMER"):
            return False
        farmer_profile = getattr(request.user, "farmer_profile", None)
        return farmer_profile is not None and farmer_profile.kyc_status == "APPROVED"
