"""
config/settings/local.py
Local development settings — uses SQLite, no PostgreSQL or Redis required.
Everything runs out of the box with just Python and the virtual environment.
"""

from .base import *  # noqa

DEBUG = True

ALLOWED_HOSTS = ["*"]

# ── SQLite (no PostgreSQL needed locally) ─────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ── No Redis — Celery tasks run synchronously (inline) ────────────────────────
CELERY_TASK_ALWAYS_EAGER    = True
CELERY_TASK_EAGER_PROPAGATES = True

# ── In-memory cache (no Redis needed) ────────────────────────────────────────
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# ── Local filesystem media storage (no S3 needed) ────────────────────────────
DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL  = "/media/"

# ── Email prints to terminal (no SMTP needed) ────────────────────────────────
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ── OTP / SMS: printed to terminal (no Twilio needed) ────────────────────────
OTP_RESEND_COOLDOWN_SECONDS = 0  # No cooldown in local dev

# ── No throttling locally ─────────────────────────────────────────────────────
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

# ── CORS: allow local Next.js and Expo ───────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = True

# ── Remove Silk profiler (not needed for local unless debugging) ──────────────
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "silk"]
MIDDLEWARE     = [m  for m  in MIDDLEWARE     if "silk" not in m]
