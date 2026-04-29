"""
config/settings/test.py
Test-specific Django settings.
Optimised for speed: fast password hasher, in-memory cache, no Celery tasks run.
"""

from .development import *  # noqa: F401, F403

# ─── Test database ────────────────────────────────────────────────────────────
# Use a separate test database (pytest-django handles setup/teardown)
DATABASES["default"]["NAME"] = "proagromark_test"  # noqa: F405

# ─── Speed optimisations ──────────────────────────────────────────────────────
# MD5 is faster than Argon2 for test runs
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# In-memory cache — no Redis needed during tests
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# ─── Disable Celery — run tasks synchronously if called ──────────────────────
CELERY_TASK_ALWAYS_EAGER   = True
CELERY_TASK_EAGER_PROPAGATES = True

# ─── Disable OTP cooldown in tests ───────────────────────────────────────────
OTP_RESEND_COOLDOWN_SECONDS = 0
OTP_EXPIRY_MINUTES          = 60   # generous expiry so tests don't race

# ─── Use local file storage (not S3) during tests ────────────────────────────
DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"
MEDIA_ROOT           = "/tmp/proagromark_test_media/"

# ─── Email — use console backend so no actual mail is sent ───────────────────
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# ─── Silence logging noise during test runs ──────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {"null": {"class": "logging.NullHandler"}},
    "root": {"handlers": ["null"]},
}
