"""Contacts: visitors of a profile share their own details with its owner.

  POST   /api/share-back/<slug>          the form on the public profile {name, phone, email, note, token}; no account needed
  GET    /dashboard/contacts             what the owner received, and a switch for each profile
  GET    /dashboard/contacts/<id>.vcf    one of them as a contact file
  GET    /dashboard/contacts.xlsx        all of them as a spreadsheet (Premium)
  DELETE /api/received/<id>              delete one (/api/contacts/<id> belongs to 1.x cards)
  DELETE /api/received                   delete all
  PUT    /api/profiles/<slug>/share-back may visitors share their details on this profile? {on}; off at first

Basic shows the newest BASIC_SHOWN. Older ones are kept, and shown with Premium.

Against spam: the form exists only where the owner switched it on, it needs a
signed token from the page that is neither too new nor too old, it has a field
that only programs fill in, links are refused, and there are limits per visitor
and per profile. The email to the owner holds the visitor's name only.
"""

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import quote

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from . import repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .mailer import send_email
from .spreadsheet import MIME, xlsx
from .validation import ValidationError, check_text, normalize_text, validate_email, validate_multiline, validate_phone
from .vcard import build_vcard, file_slug

bp = Blueprint("contacts", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
BASIC_SHOWN = 10
PER_PAGE = 50
KEPT_MAX = 5000                          # per account
NAME_LIMIT, NOTE_LIMIT = 80, 500
FORM_MIN_SECONDS, FORM_MAX_SECONDS = 2, 24 * 3600
# A web address. Not "me@company.com", and not a missing space after a full stop ("chairs.call me").
LINK_RE = re.compile(r"https?:|\bwww\.|(?<![@\w.-])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:(?:com|net|org|info|biz|xyz|top|online|site|shop"
                     r"|io|ru|cn|link|click)\b|[a-z]{2,}/\S)", re.I)


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="share-back")


def form_token(slug: str) -> str:
    """Goes into the profile page; the form sends it back."""
    return _signer().dumps(slug)


def _shown(user: Dict[str, Any]) -> Optional[int]:
    """How many of the newest contacts the plan shows; None = all."""
    return None if user["plan_info"]["premium"] else BASIC_SHOWN


def new_contacts() -> int:
    """For the menu: contacts the owner hasn't seen yet."""
    user = current_user()
    return repo.count_new_received(db(), user["id"], _shown(user)) if user and user["verified"] else 0


# ----------------------------------------------------------- the visitor

def validate_details(body: Dict[str, Any]) -> Dict[str, str]:
    out = {"name": check_text("name", "Your name", normalize_text(body.get("name")), NAME_LIMIT, True),
           "phone": validate_phone("phone", "Your phone number", normalize_text(body.get("phone")), False),
           "email": validate_email("email", "Your email address", normalize_text(body.get("email"))),
           "note": validate_multiline("note", "Your message", body.get("note"), NOTE_LIMIT)}
    if not out["phone"] and not out["email"]:
        raise ValidationError("Enter your phone number or your email address.", "phone")
    for key in ("name", "note"):
        if LINK_RE.search(out[key]):
            raise ValidationError("Web addresses can't be sent here. Please remove the link.", key)
    return out


@bp.post("/api/share-back/<slug>")
def api_share_back(slug: str):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error("Invalid request.", 400)
    row = repo.get_public_profile(db(), slug) if SLUG_RE.match(slug) else None
    if not row or not row["share_back"]:
        return api_error("This profile doesn't receive details at the moment.", 404)
    if body.get("company_site"):                       # people can't see this field
        return jsonify(sent=True)
    token = body.get("token")
    try:
        signed, since = _signer().loads(token if isinstance(token, str) else "", max_age=FORM_MAX_SECONDS, return_timestamp=True)
        if signed != slug:
            raise BadSignature("another profile")
    except SignatureExpired:
        return api_error("This page has been open for a long time. Reload it, then try again.", 400)
    except BadSignature:
        return api_error("Please reload the page, then try again.", 400)
    try:
        details = validate_details(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if (datetime.now(timezone.utc) - since).total_seconds() < FORM_MIN_SECONDS:
        return api_error("Please wait a moment, then send it again.", 429)
    # People at one event can share an address, so one visitor may send several.
    if limited("share_visitor", client_ip()) or limited("share_profile", str(row["id"])):
        return api_error("Too many details were sent. Please try again later.", 429)
    result = repo.add_received(db(), row["user_id"], row["id"], details, KEPT_MAX)
    if result == "full":
        return api_error("This profile can't receive more details at the moment.", 409)
    if result == "added":
        current_app.logger.info("profile %s received a contact", slug)
        if usage.email_on("contact_received") and not limited("share_email", str(row["user_id"])):
            owner = repo.get_user(db(), row["user_id"])
            send_email(owner["email"], "contact_received", name=details["name"], profile=_profile_name(row["data"], row["label"]))
    return jsonify(sent=True)


# ------------------------------------------------------------- the owner

def _profile_name(data: Optional[Dict[str, Any]], label: Optional[str]) -> str:
    name = (data or {}).get("name", "")
    return "%s (%s)" % (name, label) if name and label else name or label or ""


@bp.get("/dashboard/contacts")
@login_required
def contacts():
    user = current_user()
    shown = _shown(user)
    total = repo.count_received(db(), user["id"])
    available = total if shown is None else min(total, shown)
    pages = max(1, -(-available // PER_PAGE))
    page = request.args.get("page", 1, type=int) or 1
    if not 1 <= page <= pages:
        return redirect("/dashboard/contacts")
    rows = repo.received_contacts(db(), user["id"], min(PER_PAGE, shown or PER_PAGE), (page - 1) * PER_PAGE)
    repo.mark_received_seen(db(), user["id"], [r["id"] for r in rows if not r["seen"]])
    items = [dict(r, profile=_profile_name(r["data"], r["label"]), tel=re.sub(r"[^0-9+]", "", r["phone"])) for r in rows]
    profiles = [{"slug": p["slug"], "name": _profile_name(p["data"], p["label"]), "on": p["share_back"]}
                for p in repo.list_profiles(db(), user["id"])]
    return render_template("app/contacts.html", user=user, items=items, total=total, hidden=total - available, page=page, pages=pages,
                           profiles=profiles, several=len(profiles) > 1, shown=BASIC_SHOWN)


@bp.get("/dashboard/contacts/<int:contact_id>.vcf")
@login_required
def contact_file(contact_id: int):
    user = current_user()
    row = repo.received_contact(db(), user["id"], contact_id, _shown(user))
    if not row:
        abort(404)
    uid = str(uuid.uuid5(uuid.NAMESPACE_URL, "softcard:received:%d" % row["id"]))
    resp = Response(build_vcard({k: row[k] for k in ("name", "phone", "email", "note")}, uid, None))
    resp.headers["Content-Type"] = "text/vcard; charset=utf-8"
    resp.headers["Content-Disposition"] = "inline; filename=\"%s.vcf\"; filename*=UTF-8''%s.vcf" % (
        file_slug(row["name"]), quote(file_slug(row["name"])))
    return resp


@bp.get("/dashboard/contacts.xlsx")
@login_required
def contacts_spreadsheet():
    user = current_user()
    if not user["plan_info"]["premium"]:
        return redirect("/account#plan")
    rows = repo.received_contacts(db(), user["id"], KEPT_MAX, 0)
    data = xlsx("Contacts", (("Name", 28), ("Phone", 20), ("Email", 32), ("Message", 50), ("Profile", 28), ("Received (UTC)", 18)),
                ((r["name"], r["phone"], r["email"], r["note"], _profile_name(r["data"], r["label"]),
                  r["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")) for r in rows))
    resp = Response(data, mimetype=MIME)
    resp.headers["Content-Disposition"] = 'attachment; filename="softcard-contacts.xlsx"'
    return resp


@bp.delete("/api/received/<int:contact_id>")
@api_login_required
def api_delete_contact(contact_id: int):
    if not repo.delete_received(db(), current_user()["id"], contact_id):
        return api_error("This contact does not exist.", 404)
    return jsonify(deleted=1)


@bp.delete("/api/received")
@api_login_required
def api_delete_contacts():
    return jsonify(deleted=repo.delete_received(db(), current_user()["id"]))


@bp.put("/api/profiles/<slug>/share-back")
@api_login_required
def api_set_share_back(slug: str):
    body = request.get_json(silent=True)
    on = body.get("on") if isinstance(body, dict) else None
    if not isinstance(on, bool):
        return api_error("Invalid request.", 400)
    if not SLUG_RE.match(slug) or not repo.set_share_back(db(), current_user()["id"], slug, on):
        return api_error("This profile does not exist.", 404)
    return jsonify(on=on)
