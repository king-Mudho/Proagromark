"""
config/settings/staging.py
Staging environment — mirrors production but with relaxed logging and debug tools.
"""
from .production import *  # noqa

DEBUG = False

# Staging-specific allowed hosts
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="staging.proagromark.com").split(",")

# More verbose logging in staging
LOGGING["handlers"]["console"]["level"] = "DEBUG"  # noqa

# Allow staging domain in CORS
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="https://staging.proagromark.com"
).split(",")
