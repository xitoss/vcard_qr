"""Sponsors: anyone can pay a one-time price to show their logo on the home page.

  GET  /sponsor                     the sponsor page (form + Paddle checkout)
  POST /api/sponsors                {name, website, email, logo, accept} -> {token}; a pending sponsor
  GET  /api/sponsors/<token>        {"active": bool}; polled after checkout until the webhook lands
  GET  /sponsors/<id>/logo.png      the logo of an active sponsor

Checkout runs in the browser (Paddle.js overlay, js/sponsor.js). The sponsor's
random token travels in the checkout's customData; billing.paddle_webhook
calls handle_transaction() for transaction.completed, which activates the
sponsor for SPONSOR_DURATION from the moment of payment. Nothing renews.

At most SPONSOR_MAX sponsors are live at once. When every spot is in use the
footer link reads "Meet our sponsors", /sponsor shows the current sponsors
instead of the form, and POST /api/sponsors is refused. A checkout that was
opened before the last spot went is still honoured when it is paid.

Settings (environment): PADDLE_SPONSOR (one-time price id), SPONSOR_PRICE
(label, e.g. '$10'), SPONSOR_DURATION (e.g. '5 Months'; days, weeks,
months or years) and SPONSOR_MAX (default 12; 0 for no limit), plus the
Paddle settings of billing.py.
"""

import re
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, abort, current_app, jsonify, make_response, render_template, request

from . import repo
from .auth import api_error, client_ip, db, limited
from .photo import process_logo
from .validation import ValidationError, check_text, normalize_text, validate_email, validate_url

bp = Blueprint("sponsors", __name__)

NAME_LIMIT = 80
DURATION_RE = re.compile(r"^\s*(\d{1,3})\s*(day|week|month|year)s?\s*$", re.I)
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
DEFAULT_MAX = 12


def _cfg(key: str) -> str:
    return current_app.config.get(key, "") or ""


def parse_duration(value: str) -> Optional[Dict[str, Any]]:
    """'5 Months' -> {"interval": "5 months" (for PostgreSQL), "label": "5 months", "n": 5, "unit": "month"},
    or None if invalid."""
    match = DURATION_RE.match(value or "")
    if not match or int(match.group(1)) < 1:
        return None
    n, unit = int(match.group(1)), match.group(2).lower()
    text = "%d %s%s" % (n, unit, "" if n == 1 else "s")
    return {"interval": text, "label": text, "n": n, "unit": unit}


def duration() -> Optional[Dict[str, Any]]:
    """SPONSOR_DURATION, parsed (see parse_duration)."""
    return parse_duration(_cfg("SPONSOR_DURATION"))


def enabled() -> bool:
    return bool(_cfg("PADDLE_CLIENT_TOKEN") and _cfg("PADDLE_SPONSOR") and duration())


def max_sponsors() -> int:
    """SPONSOR_MAX: how many sponsors can be live at once (0 = no limit)."""
    value = _cfg("SPONSOR_MAX")
    return int(value) if value.isdigit() else DEFAULT_MAX


def slots() -> Dict[str, Any]:
    """{"full": bool, "next_end": datetime or None}: whether every sponsor spot is in use."""
    limit = max_sponsors()
    if not limit:
        return {"full": False, "next_end": None}
    row = repo.sponsor_slots(db())
    return {"full": row["live"] >= limit, "next_end": row["next_end"]}


def offer() -> Dict[str, Any]:
    d = duration()
    on = enabled()
    return {"enabled": on, "full": on and slots()["full"],
            "price": _cfg("SPONSOR_PRICE") or "", "duration": d["label"] if d else ""}


def home_sponsors() -> List[Dict[str, Any]]:
    """Active sponsors for the home page (an empty list if the table is unavailable)."""
    return [dict(s, logo="/sponsors/%d/logo.png?v=%d" % (s["id"], int(s["updated_at"].timestamp())))
            for s in repo.active_sponsors(db())]


def handle_transaction(event_id: str, event_type: str, data: Dict[str, Any]) -> Optional[str]:
    """A completed Paddle transaction: activate the sponsor it paid for.
    Returns None when the transaction is not a sponsorship."""
    token = (data.get("custom_data") or {}).get("sponsor_token")
    if not isinstance(token, str) or not TOKEN_RE.match(token):
        return None
    prices = {((item.get("price") or {}).get("id") or item.get("price_id")) for item in data.get("items") or []}
    if _cfg("PADDLE_SPONSOR") not in prices:
        current_app.logger.warning("paddle %s %s: sponsor token with an unexpected price %s", event_type, event_id, prices)
        return "wrong-price"
    d = duration()
    if not d:
        current_app.logger.error("paddle %s %s: SPONSOR_DURATION is not valid", event_type, event_id)
        return "no-duration"
    result = repo.activate_sponsor(db(), event_id, event_type, token, str(data.get("id") or ""), d["interval"])
    log = current_app.logger.warning if result == "unknown-sponsor" else current_app.logger.info
    log("paddle %s %s for sponsor %s...: %s", event_type, event_id, token[:6], result)
    return result


# ------------------------------------------------------------------ routes

@bp.get("/sponsor")
def sponsor_page():
    from .billing import CSP_BILLING
    space = slots() if enabled() else {"full": False, "next_end": None}
    checkout = {
        "environment": "production" if _cfg("PADDLE_ENV") == "production" else "sandbox",
        "token": _cfg("PADDLE_CLIENT_TOKEN"),
        "price": _cfg("PADDLE_SPONSOR"),
    } if enabled() and not space["full"] else None
    resp = make_response(render_template("sponsor.html", offer=offer(), checkout=checkout, sponsors=home_sponsors(),
                                         full=space["full"], next_end=space["next_end"]))
    if checkout:
        resp.headers["Content-Security-Policy"] = CSP_BILLING
    return resp


@bp.post("/api/sponsors")
def api_create():
    if not enabled():
        return api_error("Sponsorship isn't available right now.", 503)
    if slots()["full"]:
        return api_error("There are no sponsor spots left right now. Please check back when a spot becomes available.", 409)
    if limited("sponsor", client_ip()):
        return api_error("Too many requests. Please try again later.", 429)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error("Invalid request.", 400)
    try:
        name = check_text("name", "Company or name", normalize_text(body.get("name")), NAME_LIMIT, True)
        website = validate_url("website", "Website", normalize_text(body.get("website")))
        email = validate_email("email", "Email", normalize_text(body.get("email")))
        if not body.get("logo"):
            raise ValidationError("Upload your logo.", "logo")
        logo = process_logo(body.get("logo"), "logo", 480, 220_000)
        if body.get("accept") is not True:
            raise ValidationError("Please accept the sponsorship terms.", "accept")
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    row = repo.create_sponsor(db(), name, website, email, logo)
    current_app.logger.info("sponsor %s created (pending payment)", row["id"])
    return jsonify(token=row["token"]), 201


@bp.get("/api/sponsors/<token>")
def api_status(token: str):
    row = repo.sponsor_by_token(db(), token) if TOKEN_RE.match(token) else None
    if not row:
        return api_error("Not found.", 404)
    return jsonify(active=row["status"] == "active")


@bp.get("/sponsors/<int:sponsor_id>/logo.png")
def logo(sponsor_id: int):
    row = repo.sponsor_logo(db(), sponsor_id)
    if not row:
        abort(404)
    resp = Response(bytes(row["logo"]), mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    resp.set_etag("s%d-%d" % (sponsor_id, int(row["updated_at"].timestamp())))
    return resp.make_conditional(request)
