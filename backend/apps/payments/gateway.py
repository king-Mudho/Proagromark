"""
apps/payments/gateway.py

Paynow Zimbabwe payment gateway integration.
Supports: Card/bank (web redirect), EcoCash (USSD push), OneMoney (USSD push).

Docs: https://developers.paynow.co.zw/docs/
"""

import hashlib
import logging
import urllib.parse
from dataclasses import dataclass
from typing import Optional
from decimal import Decimal

import requests
from django.conf import settings

logger = logging.getLogger("apps.payments")


# ─── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class PaynowInitResult:
    success: bool
    redirect_url: str
    poll_url: str
    paynow_reference: str
    error: str = ""


@dataclass
class PaynowStatusResult:
    paid: bool
    amount: Decimal
    paynow_reference: str
    status: str          # "Paid" | "Awaiting Delivery" | "Cancelled" | "Disputed" | "Refunded" | "Sent"
    raw: dict


# ─── Hash helpers ─────────────────────────────────────────────────────────────

def _compute_hash(values: list[str], integration_key: str) -> str:
    """Paynow uses uppercase SHA512 of concatenated values + key."""
    combined = "".join(values) + integration_key
    return hashlib.sha512(combined.encode("utf-8")).hexdigest().upper()


def _verify_hash(data: dict, integration_key: str) -> bool:
    """Verify inbound webhook hash from Paynow."""
    received_hash = data.pop("hash", "").upper()
    values        = list(data.values())
    expected      = _compute_hash(values, integration_key)
    return received_hash == expected


def _parse_paynow_response(raw: str) -> dict:
    """Parse Paynow's URL-encoded response string into a dict."""
    return dict(urllib.parse.parse_qsl(raw))


# ─── Web (card / bank) payment ────────────────────────────────────────────────

def initiate_web_payment(
    reference: str,
    amount: Decimal,
    email: str,
    return_url: str,
    result_url: str,
    description: str,
) -> PaynowInitResult:
    """
    Initiate a standard web redirect payment via Paynow.
    Returns a redirect URL the customer is sent to.
    """
    integration_id  = settings.PAYNOW_INTEGRATION_ID
    integration_key = settings.PAYNOW_INTEGRATION_KEY

    amount_str = f"{amount:.2f}"

    payload_values = [
        integration_id,
        reference,
        amount_str,
        return_url,
        result_url,
        "",          # additionalinfo
        email,
        "Message",  # tokenize
    ]
    signature = _compute_hash(payload_values, integration_key)

    payload = {
        "id":              integration_id,
        "reference":       reference,
        "amount":          amount_str,
        "returnurl":       return_url,
        "resulturl":       result_url,
        "additionalinfo":  description,
        "authemail":       email,
        "status":          "Message",
        "hash":            signature,
    }

    try:
        resp = requests.post(
            "https://www.paynow.co.zw/interface/initiatetransaction",
            data=payload,
            timeout=30,
        )
        resp.raise_for_status()
        parsed = _parse_paynow_response(resp.text)

        if parsed.get("status", "").lower() == "ok":
            return PaynowInitResult(
                success=True,
                redirect_url=parsed.get("browserurl", ""),
                poll_url=parsed.get("pollurl", ""),
                paynow_reference=parsed.get("paynowreference", ""),
            )
        else:
            error = parsed.get("error", "Unknown Paynow error")
            logger.error("Paynow init failed: %s", error)
            return PaynowInitResult(success=False, redirect_url="", poll_url="", paynow_reference="", error=error)

    except requests.RequestException as e:
        logger.exception("Paynow HTTP error during initiation: %s", e)
        return PaynowInitResult(success=False, redirect_url="", poll_url="", paynow_reference="", error=str(e))


# ─── Mobile money (EcoCash / OneMoney) ───────────────────────────────────────

def initiate_mobile_payment(
    reference: str,
    amount: Decimal,
    email: str,
    mobile_number: str,
    method: str,           # "ecocash" | "onemoney"
    result_url: str,
    description: str,
) -> PaynowInitResult:
    """
    Initiate a USSD push payment to the customer's mobile phone.
    Returns a poll_url for checking payment status.
    """
    integration_id  = settings.PAYNOW_INTEGRATION_ID
    integration_key = settings.PAYNOW_INTEGRATION_KEY

    amount_str = f"{amount:.2f}"

    payload_values = [
        integration_id,
        reference,
        amount_str,
        "",          # returnurl (not used for mobile)
        result_url,
        "",
        email,
        "Message",
    ]
    signature = _compute_hash(payload_values, integration_key)

    payload = {
        "id":              integration_id,
        "reference":       reference,
        "amount":          amount_str,
        "returnurl":       "",
        "resulturl":       result_url,
        "additionalinfo":  description,
        "authemail":       email,
        "phone":           mobile_number,
        "method":          method.lower(),
        "status":          "Message",
        "hash":            signature,
    }

    endpoint = "https://www.paynow.co.zw/interface/remotetransaction"

    try:
        resp = requests.post(endpoint, data=payload, timeout=30)
        resp.raise_for_status()
        parsed = _parse_paynow_response(resp.text)

        status = parsed.get("status", "").lower()
        if status in ("ok", "sent"):
            return PaynowInitResult(
                success=True,
                redirect_url="",
                poll_url=parsed.get("pollurl", ""),
                paynow_reference=parsed.get("paynowreference", ""),
            )
        else:
            error = parsed.get("error", f"Paynow mobile payment failed: {status}")
            logger.error("Paynow mobile init failed: %s", error)
            return PaynowInitResult(success=False, redirect_url="", poll_url="", paynow_reference="", error=error)

    except requests.RequestException as e:
        logger.exception("Paynow HTTP error during mobile initiation: %s", e)
        return PaynowInitResult(success=False, redirect_url="", poll_url="", paynow_reference="", error=str(e))


# ─── Poll payment status ───────────────────────────────────────────────────────

def poll_payment_status(poll_url: str, integration_key: str) -> PaynowStatusResult:
    """
    Poll the Paynow poll URL to check payment status.
    Called periodically by Celery for AWAITING payments.
    """
    try:
        resp = requests.get(poll_url, timeout=20)
        resp.raise_for_status()
        parsed = _parse_paynow_response(resp.text)

        status    = parsed.get("status", "").lower()
        amount    = Decimal(parsed.get("amount", "0"))
        paynow_ref = parsed.get("paynowreference", "")

        paid = status in ("paid", "awaiting delivery")

        return PaynowStatusResult(
            paid=paid,
            amount=amount,
            paynow_reference=paynow_ref,
            status=parsed.get("status", ""),
            raw=parsed,
        )

    except (requests.RequestException, Exception) as e:
        logger.error("Paynow poll error for %s: %s", poll_url, e)
        return PaynowStatusResult(paid=False, amount=Decimal(0), paynow_reference="", status="error", raw={})


# ─── Webhook verification ─────────────────────────────────────────────────────

def verify_paynow_webhook(data: dict) -> tuple[bool, dict]:
    """
    Verify the hash on an inbound Paynow webhook POST.
    Returns (is_valid: bool, cleaned_data: dict).
    """
    data_copy = dict(data)
    integration_key = settings.PAYNOW_INTEGRATION_KEY
    is_valid = _verify_hash(data_copy, integration_key)
    return is_valid, data_copy
