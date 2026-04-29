"""
apps/core/exceptions.py — Global exception handling for DRF.
Returns consistent JSON error shapes across all endpoints.
"""

import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework.exceptions import (
    ValidationError,
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    NotFound,
    Throttled,
)

logger = logging.getLogger("apps")


class ProagromarkException(Exception):
    """Base exception for domain-specific errors."""

    def __init__(self, message: str, code: str = "error", status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class BusinessRuleViolation(ProagromarkException):
    """Raised when a business rule is violated (e.g., invalid state transition)."""

    def __init__(self, message: str):
        super().__init__(message, code="business_rule_violation", status_code=422)


class ResourceNotFound(ProagromarkException):
    def __init__(self, resource: str, identifier: str = ""):
        msg = f"{resource} not found"
        if identifier:
            msg += f": {identifier}"
        super().__init__(msg, code="not_found", status_code=404)


class PermissionDeniedError(ProagromarkException):
    def __init__(self, message: str = "You do not have permission to perform this action."):
        super().__init__(message, code="permission_denied", status_code=403)


class PaymentError(ProagromarkException):
    """
    Raised when a payment gateway call fails.
    Uses 422 (Unprocessable Entity) — HTTP 402 is not natively
    supported by DRF's response handling.
    """
    def __init__(self, message: str):
        super().__init__(message, code="payment_error", status_code=422)


class OTPError(ProagromarkException):
    pass


def _build_error_response(code: str, message, errors=None, status_code=400) -> Response:
    payload = {
        "success": False,
        "code": code,
        "message": message,
    }
    if errors:
        payload["errors"] = errors
    return Response(payload, status=status_code)


def custom_exception_handler(exc, context):
    # First call DRF's default handler to get standard response
    response = exception_handler(exc, context)

    # Handle domain exceptions
    if isinstance(exc, ProagromarkException):
        logger.warning("Domain exception: %s | code=%s", exc.message, exc.code)
        return _build_error_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
        )

    # Handle DRF validation errors
    if isinstance(exc, ValidationError):
        return _build_error_response(
            code="validation_error",
            message="Input validation failed.",
            errors=exc.detail,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        return _build_error_response(
            code="authentication_required",
            message="Authentication credentials were not provided or are invalid.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if isinstance(exc, PermissionDenied):
        return _build_error_response(
            code="permission_denied",
            message="You do not have permission to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if isinstance(exc, (NotFound, Http404)):
        return _build_error_response(
            code="not_found",
            message="The requested resource was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if isinstance(exc, Throttled):
        wait = exc.wait
        return _build_error_response(
            code="rate_limited",
            message=f"Too many requests. Try again in {int(wait)} seconds." if wait else "Too many requests.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    if isinstance(exc, DjangoValidationError):
        return _build_error_response(
            code="validation_error",
            message=str(exc.message) if hasattr(exc, "message") else str(exc),
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    # If DRF handled it (non-None response), reformat it
    if response is not None:
        return _build_error_response(
            code="error",
            message=str(response.data) if not isinstance(response.data, dict) else "An error occurred.",
            errors=response.data if isinstance(response.data, dict) else None,
            status_code=response.status_code,
        )

    # Unhandled — log and return 500
    logger.exception("Unhandled exception: %s", exc)
    return _build_error_response(
        code="internal_server_error",
        message="An unexpected error occurred. Please try again.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
