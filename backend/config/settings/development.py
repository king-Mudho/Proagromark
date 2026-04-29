"""
PROAGROMARK — Development Settings
"""

from .base import *  # noqa

DEBUG = True

ALLOWED_HOSTS = ["*"]

# Dev-only apps
INSTALLED_APPS += [
    "silk",
]

MIDDLEWARE += [
    "silk.middleware.SilkyMiddleware",
]

# Use local filesystem for media in dev
DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"

# Dev email backend
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Disable throttling in dev
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

# Django shell plus
SHELL_PLUS = "ipython"

INTERNAL_IPS = ["127.0.0.1"]

# Silk profiling
SILKY_PYTHON_PROFILER = True
SILKY_META = True
