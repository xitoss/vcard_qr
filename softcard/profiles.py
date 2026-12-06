"""Dynamic profiles: dashboard, editor, JSON API and the public profile.

  GET    /dashboard                  the owner's profiles with their QR codes
  GET    /dashboard/new              editor for a new profile
  GET    /dashboard/p/<slug>         editor for an existing profile
  GET    /dashboard/p/<slug>/card    visiting card designer (PNG drawn in the browser)
  GET    /dashboard/p/<slug>/qr      QR code designer (Premium)
  POST   /api/profiles               create   {label, data, photo}
  PUT    /api/profiles/<slug>        update   {label, data, photo | remove_photo}
  PUT    /api/profiles/<slug>/qr-design   save the QR design (Premium) {fg, bg, eye, body, frame, ball, logo, logo_size}
  DELETE /api/profiles/<slug>        delete
  GET    /p/<slug>                   the public profile (what the QR code opens)
  GET    /p/<slug>.vcf               the profile's vCard (?download=1 = attachment)
  GET    /p/<slug>/photo.jpg         the profile photo

The QR code holds only /p/<slug>, so the owner can edit the profile at any
time without reprinting the code.

profiles.premium follows the owner's current plan (repo._sync_premium): when
the owner stops being Premium, premium content is kept but hidden, and shown
again when the owner is Premium again. The same goes for the QR design
(qr_design.py): while the profile isn't Premium, the plain code is drawn.
"""

import re
from typing import Any, Dict
from urllib.parse import quote

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request

from . import repo
from .auth import api_error, api_login_required, current_user, db, login_required
from .photo import process_photo
from .qr_design import effective_design, validate_design
from .profile_schema import (ACCENTS, BLOOD_GROUPS, LANGUAGE_LEVELS, LISTS, PREMIUM_KEYS, SKILL_LIMIT, SKILLS_MAX,
                             blank_profile, display_url, full_address, present, profile_vcard, validate_profile,
                             visible_profile)
from .validation import ValidationError, check_text, normalize_text
from .vcard import file_slug

bp = Blueprint("profiles", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
LABEL_LIMIT = 60
VCARD_MIME = "text/x-vcard; charset=utf-8"
CSP_PROFILE = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'none'; "
               "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def base_url() -> str:
    return current_app.config["PUBLIC_BASE_URL"].rstrip("/") or request.host_url.rstrip("/")


def urls(row: Dict[str, Any]) -> Dict[str, str]:
    slug = row["slug"]
    version = int(row["updated_at"].timestamp())
    return {
        "url": "%s/p/%s" % (base_url(), slug),
        "path": "/p/" + slug,
        "vcf": "/p/%s.vcf" % slug,
        "edit": "/dashboard/p/" + slug,
        "card": "/dashboard/p/%s/card" % slug,
        "qr": "/dashboard/p/%s/qr" % slug,
        "photo": "/p/%s/photo.jpg?v=%d" % (slug, version) if row["has_photo"] else "",
    }


def card_view(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the dashboard shows for one profile."""
    data = row["data"]
    return dict(urls(row), slug=row["slug"], label=row["label"], name=data.get("name", ""),
                title=data.get("title", ""), org=data.get("org", ""), views=row["view_count"], premium=row["premium"],
                updated=row["updated_at"], initials=present(visible_profile(data, True))["initials"],
                qr_design=effective_design(row))


def profile_premium(user: Dict[str, Any], row=None) -> bool:
    """Premium features apply while the owner is Premium (subscription or complimentary)."""
    return user["plan_info"]["premium"]


def editor_config(user: Dict[str, Any], row=None) -> Dict[str, Any]:
    profile = None
    if row:
        profile = dict(urls(row), slug=row["slug"], label=row["label"],
                       data=dict(blank_profile(), **row["data"]), has_photo=row["has_photo"],
                       qr_design=effective_design(row))
    return {
        "profile": profile,
        "premium": profile_premium(user, row),
        "premium_keys": sorted(PREMIUM_KEYS),
        "lists": {k: v["max"] for k, v in LISTS.items()},
        "skills": {"max": SKILLS_MAX, "limit": SKILL_LIMIT},
    }


# ------------------------------------------------------------------- pages

@bp.get("/dashboard")
@login_required
def dashboard():
    user = current_user()
    cards = [card_view(r) for r in repo.list_profiles(db(), user["id"])]
    created = request.args.get("created", "")
    return render_template("app/dashboard.html", user=user, cards=cards,
                           created=created if any(c["slug"] == created for c in cards) else "",
                           at_limit=len(cards) >= user["plan_info"]["max_profiles"],
                           upgrade_url=current_app.config["UPGRADE_URL"])


@bp.get("/dashboard/new")
@login_required
def new_profile():
    user = current_user()
    if repo.count_profiles(db(), user["id"]) >= user["plan_info"]["max_profiles"]:
        return redirect("/dashboard?limit=1")
    return render_template("app/editor.html", user=user, config=editor_config(user), profile=None,
                           accents=ACCENTS, levels=LANGUAGE_LEVELS, blood_groups=BLOOD_GROUPS, upgrade_url=current_app.config["UPGRADE_URL"])


@bp.get("/dashboard/p/<slug>")
@login_required
def edit_profile(slug: str):
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    return render_template("app/editor.html", user=user, config=editor_config(user, row), profile=card_view(row),
                           accents=ACCENTS, levels=LANGUAGE_LEVELS, blood_groups=BLOOD_GROUPS, upgrade_url=current_app.config["UPGRADE_URL"])


def card_data(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the visiting card shows: the public profile content, never more."""
    d = visible_profile(row["data"], row["premium"])
    p = present(d)
    links = urls(row)
    location = full_address(d) if d["street"] else p["location"]
    return {
        "name": p["display_name"] or p["name"], "initials": p["initials"], "title": d["title"],
        "org": d["org"], "department": d["department"], "accent": d["accent"],
        "phone": d["phone"] or d["phone_work"], "email": d["email"] or d["email2"],
        "website": display_url(d["website"]), "location": location,
        "url": links["url"], "short_url": display_url(links["url"]), "photo": links["photo"],
        "file": file_slug(d["name"]), "qr_design": effective_design(row),
    }


@bp.get("/dashboard/p/<slug>/card")
@login_required
def visiting_card(slug: str):
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    return render_template("app/card.html", user=user, profile=card_view(row), card=card_data(row))


@bp.get("/dashboard/p/<slug>/qr")
@login_required
def qr_designer(slug: str):
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    premium = profile_premium(user, row)
    config = {"slug": row["slug"], "url": urls(row)["url"], "name": row["data"].get("name", "") or row["label"],
              "premium": premium, "design": row["qr_design"] or {}}
    return render_template("app/qr_design.html", user=user, profile=card_view(row), config=config, premium=premium,
                           saved_hidden=bool(row["qr_design"]) and not premium)


# --------------------------------------------------------------------- API

def _label(value: Any) -> str:
    return check_text("label", "Profile name", normalize_text(value if isinstance(value, str) else ""),
                      LABEL_LIMIT, False)


def _saved(row: Dict[str, Any], status: int = 200):
    return jsonify(dict(urls(row), slug=row["slug"], has_photo=row["has_photo"])), status


@bp.post("/api/profiles")
@api_login_required
def api_create():
    user = current_user()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error("Invalid request.", 400)
    try:
        label = _label(body.get("label"))
        premium = profile_premium(user)
        data = validate_profile(body.get("data"), premium)
        photo = process_photo(body.get("photo"))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    try:
        row = repo.create_profile(db(), user["id"], user["plan_info"]["max_profiles"], label, data, photo, premium)
    except repo.LimitReached:
        return api_error("Your %s plan allows %d profiles. Delete one or upgrade to add more."
                         % (user["plan_info"]["name"], user["plan_info"]["max_profiles"]), 403)
    current_app.logger.info("user %s created profile %s", user["id"], row["slug"])
    return _saved(row, 201)


@bp.put("/api/profiles/<slug>")
@api_login_required
def api_update(slug: str):
    user = current_user()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error("Invalid request.", 400)
    existing = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not existing:
        return api_error("This profile does not exist.", 404)
    try:
        label = _label(body.get("label"))
        premium = profile_premium(user, existing)
        data = validate_profile(body.get("data"), premium, existing["data"])
        if body.get("photo"):
            photo = process_photo(body.get("photo"))
        elif body.get("remove_photo") is True:
            photo = None
        else:
            photo = repo.KEEP_PHOTO
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    row = repo.update_profile(db(), user["id"], slug, label, data, premium, photo)
    if not row:
        return api_error("This profile does not exist.", 404)
    return _saved(row)


@bp.put("/api/profiles/<slug>/qr-design")
@api_login_required
def api_qr_design(slug: str):
    user = current_user()
    existing = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not existing:
        return api_error("This profile does not exist.", 404)
    if not profile_premium(user, existing):
        return api_error("Custom QR designs are a Premium feature.", 403)
    try:
        design = validate_design(request.get_json(silent=True))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    row = repo.set_qr_design(db(), user["id"], slug, design)
    if not row:
        return api_error("This profile does not exist.", 404)
    return jsonify(design=row["qr_design"])


@bp.delete("/api/profiles/<slug>")
@api_login_required
def api_delete(slug: str):
    user = current_user()
    if not SLUG_RE.match(slug) or not repo.delete_profile(db(), user["id"], slug):
        return api_error("This profile does not exist.", 404)
    current_app.logger.info("user %s deleted profile %s", user["id"], slug)
    return jsonify(deleted=True)


# ------------------------------------------------------------------ public

def _vcard_response(row: Dict[str, Any], data: Dict[str, Any], download: bool) -> Response:
    photo = repo.get_photo(db(), row["slug"]) if row["has_photo"] else None
    text = profile_vcard(data, photo["photo"] if photo else None, urls(row)["url"])
    resp = Response(text, mimetype="text/x-vcard")
    resp.headers["Content-Type"] = VCARD_MIME
    name = file_slug(data["name"]) + ".vcf"
    resp.headers["Content-Disposition"] = "%s; filename=\"%s\"; filename*=UTF-8''%s" % (
        "attachment" if download else "inline", name, quote(name))
    resp.headers["Cache-Control"] = "no-cache"
    return resp


def _photo_response(slug: str) -> Response:
    row = repo.get_photo(db(), slug)
    if not row:
        abort(404)
    resp = Response(bytes(row["photo"]), mimetype="image/jpeg")
    resp.set_etag("%s-%d" % (slug, int(row["updated_at"].timestamp())))
    resp.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if request.args.get("v")
                                     else "public, max-age=300")
    return resp.make_conditional(request)


@bp.get("/p/<path:name>")
def public_profile(name: str):
    if name.endswith(".vcf"):
        slug, kind = name[:-4], "vcf"
    elif name.endswith("/photo.jpg"):
        slug, kind = name[:-10], "photo"
    else:
        slug, kind = name, "page"
    if not SLUG_RE.match(slug):
        abort(404)
    if kind == "photo":
        return _photo_response(slug)

    row = repo.get_public_profile(db(), slug)
    if not row:
        abort(404)
    data = visible_profile(row["data"], row["premium"])
    if kind == "vcf":
        return _vcard_response(row, data, request.args.get("download") == "1")

    viewer = current_user()
    if not viewer or viewer["id"] != row["user_id"]:
        repo.count_view(db(), row["id"])
    links = urls(row)
    resp = Response(render_template("profile.html", p=present(data), links=links,
                                    photo_abs=base_url() + links["photo"] if links["photo"] else ""))
    resp.headers["Content-Security-Policy"] = CSP_PROFILE
    resp.headers["Cache-Control"] = "no-cache"
    return resp
