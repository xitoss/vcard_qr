"""Premium subscriptions through Paddle Billing.

  POST /api/paddle/webhook           Paddle notifications (signed); keeps subscriptions in sync
  GET  /api/account/plan             {"premium": bool}; polled after checkout until the webhook lands
  POST /api/account/billing-portal   {"url": ...} one-time link to Paddle's customer portal

Checkout itself runs in the browser (Paddle.js overlay, see js/billing.js) on
the account page. The account id travels in the checkout's customData, which
Paddle copies to the subscription and sends back in every webhook.

One-time sponsorships (sponsors.py) use the same webhook: transaction.completed
events that carry a sponsor token are passed to sponsors.handle_transaction.

Settings (environment): PADDLE_ENV (sandbox | production), PADDLE_CLIENT_TOKEN,
PADDLE_PRICE_MONTHLY, PADDLE_PRICE_YEARLY, PADDLE_WEBHOOK_SECRET and
PADDLE_API_KEY (customer portal, and cancelling when an account is deleted).
"""

import json
from typing import Any, Dict, Optional

from flask import Blueprint, current_app, jsonify, request

from . import paddle, repo, sponsors
from .auth import api_error, api_login_required, current_user, db
from .plans import PRICES, TRIAL_DAYS

bp = Blueprint("billing", __name__)

# The account page, when checkout is enabled: Paddle.js and its checkout frame.
CSP_BILLING = ("default-src 'self'; script-src 'self' https://cdn.paddle.com https://*.paddle.com; "
               "style-src 'self' 'unsafe-inline' https://cdn.paddle.com; img-src 'self' data: blob: https://*.paddle.com; "
               "connect-src 'self' https://*.paddle.com; frame-src https://buy.paddle.com https://sandbox-buy.paddle.com; "
               "object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")


class BillingError(Exception):
    """A subscription could not be handled; the message is for the user."""


def _cfg(key: str) -> str:
    return current_app.config.get(key, "") or ""


def checkout_enabled() -> bool:
    return bool(_cfg("PADDLE_CLIENT_TOKEN") and _cfg("PADDLE_PRICE_MONTHLY") and _cfg("PADDLE_PRICE_YEARLY"))


def page_context(user: Dict[str, Any]) -> Dict[str, Any]:
    """What the account page needs to show the plan and start a checkout."""
    sub = user["plan_info"]["subscription"]
    return {
        "enabled": checkout_enabled(),
        "portal": bool(_cfg("PADDLE_API_KEY")),
        "trial_days": TRIAL_DAYS,
        "prices": PRICES,
        "subscription": sub,
        "interval": PRICES.get((sub or {}).get("billing_interval") or "", None),
        "checkout": {
            "environment": "production" if _cfg("PADDLE_ENV") == "production" else "sandbox",
            "token": _cfg("PADDLE_CLIENT_TOKEN"),
            "prices": {"month": _cfg("PADDLE_PRICE_MONTHLY"), "year": _cfg("PADDLE_PRICE_YEARLY")},
            "email": user["email"],
            "user_id": str(user["id"]),
        },
    }


def cancel_before_delete(user_id: int) -> None:
    """An account with a running subscription is cancelled at Paddle before it
    is deleted, so nobody keeps paying for an account that no longer exists."""
    sub = repo.current_subscription(db(), user_id)
    if not sub:
        return
    try:
        paddle.cancel_now(_cfg("PADDLE_ENV") or "sandbox", _cfg("PADDLE_API_KEY"), sub["paddle_subscription_id"])
    except paddle.PaddleError as exc:
        current_app.logger.error("could not cancel subscription %s of user %s: %s",
                                 sub["paddle_subscription_id"], user_id, exc)
        raise BillingError("This account has an active Premium subscription that could not be cancelled "
                           "automatically. Cancel it first under Account > Manage subscription, then try again.")
    current_app.logger.info("cancelled subscription %s of user %s before deleting the account",
                            sub["paddle_subscription_id"], user_id)


# ------------------------------------------------------------------ routes

def _user_hint(data: Dict[str, Any]) -> Optional[int]:
    value = (data.get("custom_data") or {}).get("user_id")
    if isinstance(value, int):
        return value
    return int(value) if isinstance(value, str) and value.isdigit() else None


@bp.post("/api/paddle/webhook")
def paddle_webhook():
    secret = _cfg("PADDLE_WEBHOOK_SECRET")
    if not secret:
        current_app.logger.warning("Paddle webhook received but PADDLE_WEBHOOK_SECRET is not set")
        return api_error("Webhooks are not configured.", 503)
    raw = request.get_data(cache=True)
    if not paddle.verify_signature(request.headers.get("Paddle-Signature"), raw, secret):
        current_app.logger.warning("Paddle webhook with an invalid signature from %s", request.remote_addr)
        return api_error("Invalid signature.", 401)
    try:
        event = json.loads(raw)
        event_id, event_type, occurred_at = event["event_id"], event["event_type"], event["occurred_at"]
        data = event.get("data") or {}
    except (ValueError, KeyError, TypeError):
        return api_error("Invalid event.", 400)
    if event_type == "transaction.completed":
        return jsonify(ok=True, result=sponsors.handle_transaction(str(event_id), str(event_type), data) or "ignored")
    if not str(event_type).startswith("subscription."):
        return jsonify(ok=True, result="ignored")
    fields = paddle.subscription_fields(data)
    if not fields["paddle_subscription_id"] or not fields["paddle_customer_id"] or not fields["status"]:
        return api_error("Invalid subscription.", 400)
    result = repo.apply_subscription_event(db(), str(event_id), str(event_type), str(occurred_at),
                                           fields, _user_hint(data))
    log = current_app.logger.warning if result == "unknown-user" else current_app.logger.info
    log("paddle %s %s for %s: %s (status %s)", event_type, event_id, fields["paddle_subscription_id"],
        result, fields["status"])
    # Always 200 for a valid, signed event, so Paddle does not retry it forever.
    return jsonify(ok=True, result=result)


@bp.get("/api/account/plan")
@api_login_required
def api_plan():
    return jsonify(premium=current_user()["plan_info"]["premium"])


@bp.post("/api/account/billing-portal")
@api_login_required
def api_billing_portal():
    user = current_user()
    sub = repo.current_subscription(db(), user["id"]) or repo.latest_subscription(db(), user["id"])
    if not sub:
        return api_error("You don't have a subscription.", 404)
    try:
        ids = [sub["paddle_subscription_id"]] if sub["status"] != "canceled" else []
        url = paddle.portal_url(_cfg("PADDLE_ENV") or "sandbox", _cfg("PADDLE_API_KEY"), sub["paddle_customer_id"], ids)
    except paddle.PaddleError as exc:
        current_app.logger.error("customer portal for user %s failed: %s", user["id"], exc)
        return api_error("We couldn't open the billing page right now. Please try again in a few minutes.", 503)
    return jsonify(url=url)
