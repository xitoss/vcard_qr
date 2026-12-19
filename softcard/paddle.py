"""Paddle Billing: webhook signatures and the few API calls the app makes.

Paddle is the merchant of record: checkout runs in Paddle's overlay
(Paddle.js), card details never reach this server, and Paddle tells the app
about subscriptions through signed webhooks (notifications).

  verify_signature()   checks the Paddle-Signature header of a webhook
  portal_url()         a signed link to Paddle's customer portal (manage plan,
                       payment method, invoices, cancel)
  get_price()          reads a price (admin panel)
  cancel_now()         cancels a subscription immediately (account deletion)

Standard library only.
"""

import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

API_URLS = {"sandbox": "https://sandbox-api.paddle.com", "production": "https://api.paddle.com"}
SIGNATURE_TOLERANCE = 300        # seconds; older webhook timestamps are rejected (replay protection)
SYMBOLS = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}
ZERO_DECIMAL = ("JPY", "KRW", "CLP", "VND")
ACTIVE_STATUSES = ("trialing", "active", "past_due")   # past_due: Paddle is retrying the payment


class PaddleError(Exception):
    """A Paddle API call failed; the message is for the logs. status is the
    HTTP status Paddle answered, or None if there was no answer."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status


def verify_signature(header: Optional[str], body: bytes, secret: str, now: Optional[float] = None) -> bool:
    """Paddle-Signature: "ts=<unix time>;h1=<hex HMAC-SHA256 of '<ts>:<raw body>'>".

    Several h1 values may be present while a secret is being rotated."""
    if not header or not secret:
        return False
    ts, hashes = "", []
    for part in header.split(";"):
        key, _, value = part.strip().partition("=")
        if key == "ts":
            ts = value
        elif key == "h1":
            hashes.append(value)
    if not ts.isdigit() or not hashes:
        return False
    if abs((now if now is not None else time.time()) - int(ts)) > SIGNATURE_TOLERANCE:
        return False
    expected = hmac.new(secret.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, h) for h in hashes)


def _request(env: str, api_key: str, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not api_key:
        raise PaddleError("PADDLE_API_KEY is not set")
    req = urllib.request.Request(
        API_URLS.get(env, API_URLS["sandbox"]) + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json",
                 "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raise PaddleError("%s %s answered %s: %s" % (method, path, exc.code, exc.read()[:300]), exc.code) from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise PaddleError("%s %s failed: %s" % (method, path, exc)) from exc


def portal_url(env: str, api_key: str, customer_id: str, subscription_ids: List[str]) -> str:
    """A one-time link to the customer portal, valid for a short time."""
    data = _request(env, api_key, "POST", "/customers/%s/portal-sessions" % customer_id,
                    {"subscription_ids": subscription_ids})
    try:
        return data["data"]["urls"]["general"]["overview"]
    except (KeyError, TypeError) as exc:
        raise PaddleError("unexpected portal session response") from exc


def get_price(env: str, api_key: str, price_id: str) -> Dict[str, Any]:
    """A price of the catalog. The key needs the price.read permission."""
    data = _request(env, api_key, "GET", "/prices/" + price_id).get("data")
    if not isinstance(data, dict) or data.get("id") != price_id:
        raise PaddleError("unexpected price response")
    return data


def price_label(amount: int, currency: str) -> str:
    """Paddle's amount, in the smallest unit of the currency, as text: 1050, "USD" -> "$10.50"."""
    if currency in ZERO_DECIMAL:
        text = "{:,}".format(amount)
    else:
        text = "{:,}".format(amount // 100) + (".%02d" % (amount % 100) if amount % 100 else "")
    return SYMBOLS[currency] + text if currency in SYMBOLS else "%s %s" % (currency, text)


def cancel_now(env: str, api_key: str, subscription_id: str) -> None:
    _request(env, api_key, "POST", "/subscriptions/%s/cancel" % subscription_id, {"effective_from": "immediately"})


def subscription_fields(sub: Dict[str, Any]) -> Dict[str, Any]:
    """The parts of a Paddle subscription entity the app stores."""
    items = sub.get("items") or [{}]
    price = (items[0] or {}).get("price") or {}
    period = sub.get("current_billing_period") or {}
    change = sub.get("scheduled_change") or {}
    unit = price.get("unit_price") or {}
    amount, currency = str(unit.get("amount") or ""), str(unit.get("currency_code") or "")
    return {
        "paddle_subscription_id": str(sub.get("id") or ""),
        "paddle_customer_id": str(sub.get("customer_id") or ""),
        "status": str(sub.get("status") or ""),
        "price_id": str(price.get("id") or ""),
        "price_label": price_label(int(amount), currency) if amount.isdigit() and currency else "",
        "billing_interval": str((price.get("billing_cycle") or {}).get("interval") or ""),
        "current_period_end": period.get("ends_at"),
        "scheduled_cancel_at": change.get("effective_at") if change.get("action") == "cancel" else None,
    }
