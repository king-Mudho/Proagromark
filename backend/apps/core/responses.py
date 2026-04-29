"""
apps/core/responses.py — Standardized API response builders.
All views MUST use these helpers for consistency.
"""

from rest_framework.response import Response
from rest_framework import status


def success_response(data=None, message: str = "Success", status_code: int = 200, **kwargs) -> Response:
    payload = {
        "success": True,
        "message": message,
        "data": data,
        **kwargs,
    }
    return Response(payload, status=status_code)


def created_response(data=None, message: str = "Created successfully") -> Response:
    return success_response(data=data, message=message, status_code=status.HTTP_201_CREATED)


def no_content_response() -> Response:
    return Response(status=status.HTTP_204_NO_CONTENT)


def error_response(message: str, code: str = "error", errors=None, status_code: int = 400) -> Response:
    payload = {
        "success": False,
        "code": code,
        "message": message,
    }
    if errors is not None:
        payload["errors"] = errors
    return Response(payload, status=status_code)
