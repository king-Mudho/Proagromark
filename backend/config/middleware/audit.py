"""
AuditLogMiddleware — Records all mutating API calls (POST/PUT/PATCH/DELETE).
Logs user, action, path, status code, and request body summary.
"""

import json
import logging
import time

logger = logging.getLogger("apps.audit")

AUDIT_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SENSITIVE_FIELDS = {"password", "token", "otp", "pin", "secret", "cvv"}

MAX_BODY_LOG_SIZE = 2000  # characters


def _sanitize_body(body_bytes: bytes) -> dict:
    try:
        data = json.loads(body_bytes)
        if isinstance(data, dict):
            return {
                k: "***REDACTED***" if k.lower() in SENSITIVE_FIELDS else v
                for k, v in data.items()
            }
        return data
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {"raw": "<non-json body>"}


class AuditLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method not in AUDIT_METHODS:
            return self.get_response(request)

        start_time = time.monotonic()

        # Read body safely
        body = b""
        if hasattr(request, "body"):
            try:
                body = request.body
            except Exception:
                body = b""

        response = self.get_response(request)
        duration_ms = round((time.monotonic() - start_time) * 1000, 2)

        user = getattr(request, "user", None)
        user_id = user.id if user and user.is_authenticated else None

        sanitized = _sanitize_body(body)
        body_summary = json.dumps(sanitized)[:MAX_BODY_LOG_SIZE]

        logger.info(
            "AUDIT | user=%s | method=%s | path=%s | status=%s | duration=%sms | body=%s",
            user_id,
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            body_summary,
        )

        return response
