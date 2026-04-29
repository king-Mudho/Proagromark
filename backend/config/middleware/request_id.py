"""
RequestIDMiddleware — Injects a unique request ID into every request.
Used for distributed tracing and audit logging.
"""

import uuid
import threading

_request_local = threading.local()


def get_current_request_id() -> str:
    return getattr(_request_local, "request_id", "unknown")


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.request_id = request_id
        _request_local.request_id = request_id

        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        return response
