"""Analytics for the admin panel (V3): where sign-ups and income come from.

Where a visitor came from
  On the first page a visitor opens, a first-party cookie (FROM_COOKIE, 30 days)
  remembers the source, a detail and the kind of page. At sign-up it is saved on
  the account (users.signup_source, signup_detail, signup_page). Nothing is sent
  to another service, and guests who never sign up leave nothing in the database.

  The source, in this order:
    ?ref=<x> on Softcard's own links           softcard:<x>   (ref=friend comes from /r/<code>, see referrals.py)
    ?gclid= (Google Ads adds it)                google-ads
    ?utm_source=<x>                             utm:<x>        (the campaign is the detail)
    the site that sent the visitor              google, bing, facebook, instagram, whatsapp, linkedin, x, ...
    nothing                                     direct

Income
  Every completed Paddle transaction with an amount is saved in `payments` (from
  the transaction.completed webhook and from the daily check, reconcile.py): what
  was bought (month, year, credits, sponsor), the amounts Paddle reports (total,
  tax, fee, earnings) and the buyer's country. A refund (adjustment webhook) marks
  the payment refunded.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlsplit

from flask import Flask, Response, current_app, request

from . import repo

FROM_COOKIE = "qrc_from"
FROM_DAYS = 30
REF_RE = re.compile(r"^[a-z0-9-]{1,30}$")
TEXT_RE = re.compile(r"[^A-Za-z0-9 ._:/-]")

# Host (or the end of it) -> source name.
SITES = (("google.", "google"), ("bing.com", "bing"), ("duckduckgo.com", "duckduckgo"), ("yahoo.", "yahoo"),
         ("facebook.com", "facebook"), ("fb.com", "facebook"), ("fb.me", "facebook"), ("messenger.com", "facebook"),
         ("instagram.com", "instagram"), ("whatsapp.com", "whatsapp"), ("wa.me", "whatsapp"),
         ("linkedin.com", "linkedin"), ("lnkd.in", "linkedin"), ("t.co", "x"), ("twitter.com", "x"), ("x.com", "x"),
         ("t.me", "telegram"), ("telegram.org", "telegram"), ("youtube.com", "youtube"), ("tiktok.com", "tiktok"),
         ("reddit.com", "reddit"), ("chatgpt.com", "chatgpt"), ("openai.com", "chatgpt"), ("claude.ai", "claude"))

# First path part -> kind of page.
PAGES = {"": "home", "p": "profile", "c": "profile", "e": "event", "i": "invitation", "j": "job", "jobs": "job",
         "articles": "article", "qr": "static-qr", "register": "register", "login": "login", "r": "invite-link",
         "sponsor": "sponsor", "privacy": "legal", "terms": "legal", "refunds": "legal"}

# Paths that never set the cookie: files, the API, signed-in pages.
SKIP = ("/api/", "/assets/", "/dashboard", "/account", "/auth/", "/checkout", "/verify-email", "/healthz", "/version")


def _clean(text: str, n: int = 80) -> str:
    return TEXT_RE.sub("", text or "")[:n]


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def page_kind(path: str) -> str:
    first = path.strip("/").split("/")[0] if path else ""
    return PAGES.get(first, "other")


def classify(args: Dict[str, str], referrer: str, own_hosts: Tuple[str, ...]) -> Tuple[str, str]:
    """(source, detail) for a first visit."""
    ref = (args.get("ref") or "").strip().lower()
    if REF_RE.match(ref):
        return "softcard:" + ref, ""
    if args.get("gclid") or args.get("gbraid") or args.get("wbraid"):
        return "google-ads", _clean(args.get("utm_campaign", ""))
    utm = _clean((args.get("utm_source") or "").strip().lower(), 30)
    if utm:
        return "utm:" + utm, _clean(args.get("utm_campaign", ""))
    host = _host(referrer)
    if not host or host in own_hosts:
        return "direct", ""
    for end, name in SITES:
        if host == end or host.endswith("." + end) or (end.endswith(".") and (host.startswith(end) or ("." + end) in host)):
            return name, host
    return "site", _clean(host, 80)


def encode(source: str, detail: str, page: str) -> str:
    return "|".join(_clean(x).replace("|", "") for x in (source, detail, page))


def decode(value: Optional[str]) -> Optional[Dict[str, str]]:
    parts = (value or "").split("|")
    if len(parts) != 3 or not parts[0]:
        return None
    return {"source": _clean(parts[0], 40), "detail": _clean(parts[1]), "page": _clean(parts[2], 20)}


def set_from_cookie(resp: Response, source: str, detail: str, page: str) -> None:
    resp.set_cookie(FROM_COOKIE, encode(source, detail, page), max_age=FROM_DAYS * 86400, httponly=True, samesite="Lax",
                    secure=current_app.config.get("SESSION_COOKIE_SECURE", False))


def init_app(app: Flask) -> None:
    @app.after_request
    def remember_first_visit(resp: Response) -> Response:
        """The first page of a visitor: remember where they came from (only on plain public pages)."""
        if (request.method != "GET" or resp.status_code != 200 or resp.mimetype != "text/html"
                or resp.cache_control.public or FROM_COOKIE in request.cookies or request.path.startswith(SKIP)):
            return resp
        own = tuple(h for h in (_host(app.config.get("PUBLIC_BASE_URL", "")), request.host.split(":")[0].lower()) if h)
        source, detail = classify(request.args, request.headers.get("Referer", ""), own)
        set_from_cookie(resp, source, detail, page_kind(request.path))
        return resp


def save_signup(user_id: int) -> None:
    """At sign-up: copy the visitor's source (and who invited them, see referrals.py) onto the account."""
    found = decode(request.cookies.get(FROM_COOKIE))
    if not found:
        found = {"source": "direct", "detail": "", "page": ""}
    referrer = None
    if found["source"] == "friend":
        referrer = repo.user_by_referral_code(_db(), found["detail"])
        if referrer == user_id:
            referrer = None
    repo.set_signup_source(_db(), user_id, found["source"], found["detail"], found["page"], referrer)


def _db():
    return current_app.extensions["softcard.db"]


# ------------------------------------------------------------------ income

def _int(value: Any) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


def payment_kind(data: Dict[str, Any]) -> str:
    """What a transaction paid for."""
    from . import pricing
    custom = data.get("custom_data") or {}
    if custom.get("purpose") == "credits":
        return "credits"
    if custom.get("sponsor_token"):
        return "sponsor"
    if data.get("subscription_id"):
        interval = repo.subscription_interval(_db(), str(data["subscription_id"]))
        if not interval:
            for item in data.get("items") or []:
                interval = ((item.get("price") or {}).get("billing_cycle") or {}).get("interval") or interval
        return interval if interval in ("month", "year") else "other"
    prices = {str((item.get("price") or {}).get("id") or item.get("price_id") or "") for item in data.get("items") or []}
    return "sponsor" if prices & pricing.sponsor_price_ids() else "other"


def record_payment(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A completed transaction: save it once. Returns the new row (None if it was saved before or has no amount)."""
    txn = str(data.get("id") or "")
    totals = (data.get("details") or {}).get("totals") or {}
    total = _int(totals.get("grand_total") or totals.get("total"))
    if not txn or total <= 0:                     # the start of a free trial is a transaction of 0
        return None
    custom = data.get("custom_data") or {}
    user_id = custom.get("user_id")
    user_id = int(user_id) if str(user_id or "").isdecimal() else None
    sub_id = str(data.get("subscription_id") or "")
    if user_id is None and sub_id:
        user_id = repo.subscription_user(_db(), sub_id)
    if user_id is not None and not repo.user_exists(_db(), user_id):
        user_id = None
    paid = data.get("billed_at") or data.get("updated_at") or data.get("created_at")
    try:
        paid_at = datetime.fromisoformat(str(paid).replace("Z", "+00:00")) if paid else datetime.now(timezone.utc)
    except ValueError:
        paid_at = datetime.now(timezone.utc)
    return repo.add_payment(_db(), {
        "paddle_transaction_id": txn, "user_id": user_id, "kind": payment_kind(data),
        "paddle_subscription_id": sub_id, "paddle_customer_id": str(data.get("customer_id") or ""),
        "currency": str(totals.get("currency_code") or data.get("currency_code") or "")[:3].upper(),
        "total": total, "tax": _int(totals.get("tax")), "fee": _int(totals.get("fee")),
        "earnings": _int(totals.get("earnings")), "country": _country(data), "paid_at": paid_at})


def _country(data: Dict[str, Any]) -> str:
    """The buyer's country: in the event when Paddle includes the address, else asked from Paddle (best effort)."""
    code = ((data.get("address") or {}).get("country_code") or "")
    if not code and data.get("customer_id") and data.get("address_id"):
        from . import paddle
        try:
            found = paddle.get_address(current_app.config.get("PADDLE_ENV") or "sandbox",
                                       current_app.config.get("PADDLE_API_KEY") or "",
                                       str(data["customer_id"]), str(data["address_id"]))
            code = found.get("country_code") or ""
        except Exception as exc:                  # no key or no permission: the country stays empty
            current_app.logger.info("no country for transaction %s: %s", data.get("id"), exc)
    code = str(code).upper()
    return code if re.match(r"^[A-Z]{2}$", code) else ""


def handle_adjustment(event_id: str, event_type: str, data: Dict[str, Any]) -> str:
    """adjustment.created / adjustment.updated: an approved refund marks the payment refunded
    and takes back credits earned through it by an inviter (referrals.py)."""
    from . import referrals
    if data.get("action") != "refund" or data.get("status") != "approved":
        return "ignored"
    txn = str(data.get("transaction_id") or "")
    if not txn or not repo.mark_payment_refunded(_db(), txn):
        return "unknown-payment"
    referrals.take_back(txn)
    current_app.logger.info("paddle %s %s: payment %s refunded", event_type, event_id, txn)
    return "ok"
