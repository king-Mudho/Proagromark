"""
apps/core/utils.py — Shared utility functions.
"""

import hashlib
import random
import string
import uuid
from typing import Optional
from django.utils import timezone
from datetime import timedelta


def generate_otp(length: int = 6) -> str:
    """Generate a numeric OTP of given length."""
    return "".join(random.choices(string.digits, k=length))


def generate_reference(prefix: str = "PAM") -> str:
    """Generate a unique transaction reference."""
    uid = uuid.uuid4().hex[:8].upper()
    ts = timezone.now().strftime("%Y%m%d%H%M")
    return f"{prefix}-{ts}-{uid}"


def mask_phone(phone: str) -> str:
    """Mask phone number: +2637***1234"""
    if not phone or len(phone) < 6:
        return phone
    return phone[:4] + "***" + phone[-4:]


def mask_email(email: str) -> str:
    """Mask email: j***@gmail.com"""
    if not email or "@" not in email:
        return email
    local, domain = email.split("@", 1)
    return local[0] + "***@" + domain


def calculate_commission(amount: float, commission_percent: float) -> dict:
    """
    Calculate platform commission and farmer payout.
    Returns dict with gross, commission, net.
    """
    commission = round(amount * (commission_percent / 100), 2)
    net = round(amount - commission, 2)
    return {
        "gross": round(amount, 2),
        "commission_percent": commission_percent,
        "commission_amount": commission,
        "net_payout": net,
    }


def is_otp_expired(created_at, expiry_minutes: int = 10) -> bool:
    """Check if OTP has expired."""
    return timezone.now() > created_at + timedelta(minutes=expiry_minutes)


def get_client_ip(request) -> Optional[str]:
    """Extract real client IP from request headers."""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def chunks(lst, n):
    """Yield successive n-sized chunks from a list."""
    for i in range(0, len(lst), n):
        yield lst[i: i + n]
