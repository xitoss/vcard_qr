"""Payments through Paddle Billing: the checkout page and Premium subscriptions.

  GET  /checkout                     the page where every payment is completed (see checkout_page)
  POST /api/paddle/webhook           Paddle notifications (signed); keeps subscriptions in sync
  POST /api/checkout/confirm         {transaction}; asks Paddle about a payment whose webhook isn't here yet
  GET  /api/account/plan             {"premium": bool}; polled after checkout until the webhook lands
  GET  /api/account/credits?txn=...  {"added": bool}; the same for a credit pack
  POST /api/account/billing-portal   {"url": ...} one-time link to Paddle's customer portal

Checkout itself runs in the browser (Paddle.js overlay, see js/checkout.js) on
the checkout page. It is the only page that loads Paddle, and the "default
payment link" in the Paddle dashboard. The account id travels in the checkout's
customData, which Paddle copies to the subscription and sends back in every
webhook.

One-time payments use the same webhook: transaction.completed events for a
credit pack go to usage.handle_purchase, those that carry a sponsor token to
sponsors.handle_transaction.

Settings (environment): PADDLE_ENV (sandbox | production), PADDLE_CLIENT_TOKEN,
PADDLE_WEBHOOK_SECRET and PADDLE_API_KEY (customer portal, reading prices, and
cancelling when an account is deleted). The prices are set in the admin panel
(pricing.py).
"""

import base64
import calendar
import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

from flask import Blueprint, current_app, jsonify, make_response, redirect, render_template, request

from . import analytics, paddle, pricing, reconcile, referrals, repo, sponsors, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required

bp = Blueprint("billing", __name__)

TRANSACTION_RE = re.compile(r"^txn_[a-z0-9]{10,60}$")

# The checkout page: Paddle.js and its checkout frame.
CSP_BILLING = ("default-src 'self'; script-src 'self' https://cdn.paddle.com https://*.paddle.com; "
               "style-src 'self' 'unsafe-inline' https://cdn.paddle.com https://sandbox-cdn.paddle.com; img-src 'self' data: blob: https://*.paddle.com; "
               "connect-src 'self' https://*.paddle.com; frame-src https://buy.paddle.com https://sandbox-buy.paddle.com; "
               "object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")


class BillingError(Exception):
    """A subscription could not be handled; the message is for the user."""


def _cfg(key: str) -> str:
    return current_app.config.get(key, "") or ""


def checkout_enabled() -> bool:
    return bool(_cfg("PADDLE_CLIENT_TOKEN") and pricing.price_id("month") and pricing.price_id("year"))


def page_context(user: Dict[str, Any]) -> Dict[str, Any]:
    """What the account page needs to show the plan and offer Premium."""
    sub = user["plan_info"]["subscription"]
    prices, offer = pricing.premium_prices(), pricing.offer_to(user)
    paying = None
    if sub and sub["billing_interval"] in prices:
        # What this subscriber pays, which can differ from the price sold now.
        interval = sub["billing_interval"]
        current = (pricing.price_id(interval), pricing.price_id(interval + "_no_trial"))
        sold = prices[interval]["amount"] if sub["price_id"] in current else ""
        paying = dict(prices[interval], amount=sub["price_label"] or sold)
    return {
        "enabled": checkout_enabled(),
        "portal": bool(_cfg("PADDLE_API_KEY")),
        "trial_days": offer["trial_days"],
        "trial_used": offer["trial_used"],
        "prices": prices,
        "subscription": sub,
        "interval": paying,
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


def move_receipts(user_id: int, email: str) -> bool:
    """After a change of the account's address: tell Paddle, which sends the receipts.
    False if the account has a subscription and Paddle still has the old address."""
    sub = repo.current_subscription(db(), user_id)
    if not sub or not sub["paddle_customer_id"]:
        return True
    try:
        paddle.set_customer_email(_cfg("PADDLE_ENV") or "sandbox", _cfg("PADDLE_API_KEY"), sub["paddle_customer_id"], email)
    except paddle.PaddleError as exc:
        current_app.logger.error("Paddle still has the old email of user %s (customer %s): %s",
                                 user_id, sub["paddle_customer_id"], exc)
        return False
    return True


# ------------------------------------------------------------ checkout page

def first_charge(plan: str, today: date, trial_days: int) -> date:
    """When a subscription started today is charged for the first time after
    today: at the end of the trial, or else when the first period ends."""
    if trial_days:
        return today + timedelta(days=trial_days)
    months = today.month - 1 + (12 if plan == "year" else 1)
    year, month = today.year + months // 12, months % 12 + 1
    return date(year, month, min(today.day, calendar.monthrange(year, month)[1]))


def _checkout(view: str, open_options: Optional[Dict[str, Any]] = None, poll: Optional[Dict[str, str]] = None, **context: Any):
    """Render the checkout page. With open_options (for Paddle.Checkout.open)
    the page loads Paddle; poll says how to find out that the webhook arrived."""
    config = {
        "environment": pricing.environment(),
        "token": _cfg("PADDLE_CLIENT_TOKEN"),
        "open": open_options,
        "poll": poll,
    } if open_options else None
    resp = make_response(render_template("checkout.html", view=view, config=config, **context))
    if config:
        resp.headers["Content-Security-Policy"] = CSP_BILLING
    return resp


@bp.get("/checkout")
def checkout_page():
    """Where every payment is completed:

      ?_ptxn=txn_...          a link made by Paddle (pay an invoice, update a card); Paddle.js opens it
      ?sponsor=<token>        a sponsorship created by the form on /sponsor
      ?plan=month|year        Premium; needs a login, so that the right account is upgraded
      ?credits=pack1          a credit pack (pricing.PACKS); needs a login too

    js/checkout.js adds &paid=1&txn=txn_... when Paddle has taken the payment, so that
    reloading the page keeps waiting for the webhook instead of offering to
    pay again.
    """
    transaction = request.args.get("_ptxn", "")
    if transaction:
        if not _cfg("PADDLE_CLIENT_TOKEN") or not TRANSACTION_RE.match(transaction):
            return _checkout("gone" if _cfg("PADDLE_CLIENT_TOKEN") else "unavailable")
        return _checkout("link", {"transactionId": transaction})
    if request.args.get("sponsor"):
        return _sponsor_checkout(request.args["sponsor"])
    if request.args.get("plan") in ("month", "year"):
        return _premium_checkout()
    if request.args.get("credits") in pricing.PACKS:
        return _credits_checkout()
    return _checkout("choose")


@login_required
def _premium_checkout():
    user, plan = current_user(), request.args["plan"]
    paid = request.args.get("paid") == "1"
    if user["plan_info"]["premium"]:
        return _checkout("premium", paid=paid)
    if not checkout_enabled():
        upgrade_url = current_app.config["UPGRADE_URL"]
        return redirect(upgrade_url) if upgrade_url else _checkout("unavailable")
    prices, offer = pricing.premium_prices(), pricing.offer_to(user)
    return _checkout("plan", {
        "items": [{"priceId": offer[plan], "quantity": 1}],
        "customer": {"email": user["email"]},
        "customData": {"user_id": str(user["id"])},
        "settings": {"allowLogout": False},
    }, {"url": "/api/account/plan", "key": "premium"}, paid=paid, price=prices[plan],
        other=prices["month" if plan == "year" else "year"],
        trial_days=offer["trial_days"], trial_used=offer["trial_used"],
        charge_on=first_charge(plan, datetime.now(timezone.utc).date(), offer["trial_days"]))


@login_required
def _credits_checkout():
    user, kind = current_user(), request.args["credits"]
    paid = request.args.get("paid") == "1"
    if user["plan_info"]["unlimited"] and not paid:        # the free trial still uses credits: it may buy them
        return _checkout("credits-premium")
    pack = next((p for p in pricing.credit_packs() if p["kind"] == kind), None)
    if not pack or not _cfg("PADDLE_CLIENT_TOKEN"):
        return _checkout("unavailable")
    return _checkout("credits", {
        "items": [{"priceId": pack["id"], "quantity": 1}],
        "customer": {"email": user["email"]},
        "customData": {"user_id": str(user["id"]), "purpose": "credits"},
        "settings": {"allowLogout": False},
    }, {"url": "/api/account/credits", "key": "added", "txn": True}, paid=paid, pack=pack,
        credits=usage.credits(user), others=[p for p in pricing.credit_packs() if p["kind"] != kind])


def _sponsor_checkout(token: str):
    if not sponsors.enabled():
        return _checkout("unavailable")
    sponsor = repo.sponsor_by_token(db(), token) if sponsors.TOKEN_RE.match(token) else None
    if not sponsor:
        return _checkout("gone")
    if sponsor["status"] == "active":
        live = not sponsor["hidden"] and sponsor["ends_at"] > datetime.now(timezone.utc)
        return _checkout("sponsor-live" if live else "gone", sponsor=sponsor)
    paid = request.args.get("paid") == "1"
    if not paid and sponsors.slots()["full"]:
        return _checkout("full")
    logo = repo.sponsor_logo(db(), sponsor["id"], public=False)
    options = {
        "items": [{"priceId": pricing.price_id("sponsor"), "quantity": 1}],
        "customData": {"sponsor_token": token},
    }
    if sponsor["email"]:
        options["customer"] = {"email": sponsor["email"]}
    # The logo of an unpaid sponsor has no public address: only this page shows it.
    return _checkout("sponsor", options, {"url": "/api/sponsors/" + token, "key": "active"}, paid=paid, sponsor=sponsor,
                     offer=sponsors.offer(), logo="data:image/png;base64," + base64.b64encode(bytes(logo["logo"])).decode())


# ------------------------------------------------------------------ routes

def _user_hint(data: Dict[str, Any]) -> Optional[int]:
    value = (data.get("custom_data") or {}).get("user_id")
    if isinstance(value, int):
        return value
    return int(value) if isinstance(value, str) and value.isdigit() else None


def record_payment(data: Dict[str, Any]) -> None:
    """Save the payment for the analytics (V3) and give an inviter their credits (V4). Never stops the webhook:
    the daily check (reconcile.py) saves a payment that was missed."""
    try:
        referrals.credit_for_payment(analytics.record_payment(data))
    except Exception:
        current_app.logger.exception("could not save payment %s", data.get("id"))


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
        result = usage.handle_purchase(str(event_id), str(event_type), data)
        if result is None:
            result = sponsors.handle_transaction(str(event_id), str(event_type), data)
        record_payment(data)
        return jsonify(ok=True, result=result or "ignored")
    if event_type in ("adjustment.created", "adjustment.updated"):
        return jsonify(ok=True, result=analytics.handle_adjustment(str(event_id), str(event_type), data))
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


@bp.post("/api/checkout/confirm")
def api_confirm():
    """The answer says nothing about the payment: the page keeps polling as before."""
    body = request.get_json(silent=True)
    transaction = body.get("transaction") if isinstance(body, dict) else None
    if not isinstance(transaction, str) or not TRANSACTION_RE.match(transaction):
        return api_error("Invalid request.", 400)
    if not _cfg("PADDLE_API_KEY"):
        return jsonify(ok=False)
    if limited("confirm", client_ip()):
        return api_error("Too many requests. Please try again later.", 429)
    try:
        result = reconcile.confirm(transaction)
    except paddle.PaddleError as exc:
        current_app.logger.warning("could not confirm %s: %s", transaction, exc)
        return jsonify(ok=False)
    current_app.logger.info("asked Paddle about %s: %s", transaction, result)
    return jsonify(ok=True)


@bp.get("/api/account/plan")
@api_login_required
def api_plan():
    return jsonify(premium=current_user()["plan_info"]["premium"])


@bp.get("/api/account/credits")
@api_login_required
def api_credits():
    """Has the credit pack bought in this transaction been added to the account?"""
    txn = request.args.get("txn", "")
    added = bool(TRANSACTION_RE.match(txn)) and repo.has_purchase(db(), current_user()["id"], txn)
    return jsonify(added=added)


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
