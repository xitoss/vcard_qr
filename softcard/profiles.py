"""Dynamic profiles: dashboard, editor, JSON API and the public profile.

  GET    /dashboard/profiles         the owner's profiles with their QR codes (/dashboard is the overview, overview.py)
  GET    /dashboard/new              editor for a new profile
  GET    /dashboard/p/<slug>         editor for an existing profile
  GET    /dashboard/p/<slug>/preview the owner's profile in any design (?design=&accent=), without saving it
  GET    /dashboard/p/<slug>/share   share kit: QR code (design is Premium), visiting card, email
                                     signature; /card and /qr redirect to its tabs
  GET    /dashboard/p/<slug>/stats   views and saved contacts: totals, and per day with Premium
  POST   /api/profiles               create   {label, data, photo, logo}
  PUT    /api/profiles/<slug>        update   {label, data, photo | remove_photo, logo | remove_logo}
  PUT    /api/profiles/<slug>/qr-design   save the QR design (Premium) {fg, bg, eye, body, frame, ball, logo, logo_size}
  PUT    /api/profiles/<slug>/address     choose a custom address (Premium) {address}; DELETE removes it
  PUT    /api/profiles/<slug>/listed      may search engines show it? {listed}; off at first
  DELETE /api/profiles/<slug>        delete
  GET    /p/<slug>                   the public profile (what the QR code opens)
  GET    /p/<slug>/contact.vcf       the profile's vCard, opened by Save contact (always inline)
  GET    /p/<slug>.vcf               the same vCard named after the person (?download=1 = attachment, for Android)
  GET    /p/<address>                the same profile at its custom address (addresses.py); earlier ones redirect
  GET    /p/<slug>/photo.jpg         the profile photo
  GET    /p/<slug>/logo.png          the company logo

The QR code holds only /p/<slug>, so the owner can edit the profile at any
time without reprinting the code. That includes the custom address: links that
people copy and share use it (urls()["link"]), the QR code never does.

profiles.premium follows the owner's current plan (repo._sync_premium): when
the owner stops being Premium, premium content is kept but hidden, and shown
again when the owner is Premium again. The same goes for the QR design
(qr_design.py): while the profile isn't Premium, the plain code is drawn.
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from urllib.parse import quote

from flask import Blueprint, Response, abort, current_app, jsonify, make_response, redirect, render_template, request

from . import repo
from .addresses import ADDRESS_RE, EARLIER_KEPT, GRACE_DAYS, MAX_LENGTH, MIN_LENGTH, validate_address
from . import contacts, google_wallet
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .photo import contact_photo, process_logo, process_photo
from .qr_design import effective_design, validate_design
from .professions import PROFESSIONS
from .profile_schema import (ACCENTS, BLOOD_GROUPS, DESIGNS, LANGUAGE_LEVELS, LISTS, PREMIUM_KEYS, SKILL_LIMIT,
                             SKILLS_MAX, blank_profile, display_url, full_address, present, profile_vcard, validate_profile,
                             visible_profile)
from .validation import ValidationError, check_text, normalize_text
from .vcard import contact_qr_text, file_slug

bp = Blueprint("profiles", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
LABEL_LIMIT = 60
VCARD_MIME = "text/x-vcard; charset=utf-8"
CSP_PROFILE = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src %s; "
               "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def base_url() -> str:
    return current_app.config["PUBLIC_BASE_URL"].rstrip("/") or request.host_url.rstrip("/")


def urls(row: Dict[str, Any]) -> Dict[str, str]:
    slug = row["slug"]
    version = int(row["updated_at"].timestamp())
    public = row["address"] if row["premium"] and row["address"] else slug
    return {
        "url": "%s/p/%s" % (base_url(), slug),            # permanent: for the QR code
        "link": "%s/p/%s" % (base_url(), public),         # to show, copy and share
        "path": "/p/" + slug,
        "vcf": "/p/%s/contact.vcf" % slug,
        "edit": "/dashboard/p/" + slug,
        "share": "/dashboard/p/%s/share" % slug,
        "card": "/dashboard/p/%s/share#card" % slug,
        "qr": "/dashboard/p/%s/share#qr" % slug,
        "signature": "/dashboard/p/%s/share#signature" % slug,
        "stats": "/dashboard/p/%s/stats" % slug,
        "photo": "/p/%s/photo.jpg?v=%d" % (slug, version) if row["has_photo"] else "",
        "logo": "/p/%s/logo.png?v=%d" % (slug, version) if row["has_logo"] else "",
    }


def card_view(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the dashboard shows for one profile."""
    data = row["data"]
    return dict(urls(row), slug=row["slug"], label=row["label"], name=data.get("name", ""),
                title=data.get("title", ""), org=data.get("org", ""), views=row["view_count"], saves=row["save_count"], premium=row["premium"], listed=row["listed"],
                updated=row["updated_at"], initials=present(visible_profile(data, True))["initials"],
                qr_design=effective_design(row))


def profile_premium(user: Dict[str, Any], row=None) -> bool:
    """Premium features apply while the owner is Premium (subscription or complimentary)."""
    return user["plan_info"]["premium"]


def editor_config(user: Dict[str, Any], row=None) -> Dict[str, Any]:
    profile = None
    if row:
        profile = dict(urls(row), slug=row["slug"], label=row["label"],
                       data=dict(blank_profile(), **row["data"]), has_photo=row["has_photo"], has_logo=row["has_logo"],
                       qr_design=effective_design(row))
    return {
        "profile": profile,
        "premium": profile_premium(user, row),
        "premium_keys": sorted(PREMIUM_KEYS),
        "lists": {k: v["max"] for k, v in LISTS.items()},
        "skills": {"max": SKILLS_MAX, "limit": SKILL_LIMIT},
    }


# ------------------------------------------------------------------- pages

@bp.get("/dashboard/profiles")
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
        return redirect("/dashboard/profiles?limit=1")
    return render_template("app/editor.html", user=user, config=editor_config(user), profile=None,
                           accents=ACCENTS, designs=DESIGNS, levels=LANGUAGE_LEVELS, blood_groups=BLOOD_GROUPS, upgrade_url=current_app.config["UPGRADE_URL"])


@bp.get("/dashboard/p/<slug>")
@login_required
def edit_profile(slug: str):
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    return render_template("app/editor.html", user=user, config=editor_config(user, row), profile=card_view(row),
                           accents=ACCENTS, designs=DESIGNS, levels=LANGUAGE_LEVELS, blood_groups=BLOOD_GROUPS, upgrade_url=current_app.config["UPGRADE_URL"])


@bp.get("/dashboard/p/<slug>/preview")
@login_required
def preview_design(slug: str):
    """Basic owners can look at the Premium designs too, with the content their plan shows."""
    row = repo.get_own_profile(db(), current_user()["id"], slug) if SLUG_RE.match(slug) else None
    design, accent = request.args.get("design", ""), request.args.get("accent", "")
    if not row or design not in DESIGNS:
        abort(404)
    data = dict(visible_profile(row["data"], row["premium"]), design=design)
    if row["premium"] and accent in ACCENTS:
        data["accent"] = accent
    profession = request.args.get("profession")
    if row["premium"] and profession is not None and (profession == "" or profession in PROFESSIONS):
        data["profession"] = profession
    return _profile_page(row, data, preview=DESIGNS[design])


# Visiting card designs: (key, name, Premium only). They are drawn by card-designs.js.
CARD_DESIGNS = (
    ("simple", "Simple", False), ("classic", "Classic", True), ("bold", "Bold", True),
    ("portrait", "Portrait", True), ("corner", "Corner", True), ("wave", "Wave", True),
    ("executive", "Executive", True), ("glass", "Glass", True), ("ribbon", "Ribbon", True),
    ("mono", "Mono", True), ("terminal", "Terminal", True),
)


def card_data(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the visiting card shows: the public profile content, never more."""
    d = visible_profile(row["data"], row["premium"])
    p = present(d)
    links = urls(row)
    return {
        "name": p["display_name"] or p["name"], "initials": p["initials"], "title": d["title"],
        "org": d["org"], "department": d["department"], "org_reg": d["org_reg"], "accent": d["accent"],
        "phone": d["phone"] or d["phone_work"], "email": d["email"] or d["email2"],
        "website": display_url(d["website"]),
        # Every part that is filled in: the full address, or just the city and country, or nothing.
        "address": full_address(d), "blood_group": p["blood_group"],
        "url": links["url"], "link": links["link"], "photo": links["photo"], "logo": links["logo"],
        "file": file_slug(d["name"]), "qr_design": effective_design(row), "contact": contact_qr_text(d),
    }


def signature_data(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the email signature can show: public profile content, with absolute links (for email)."""
    d = visible_profile(row["data"], row["premium"])
    p = present(d)
    links = urls(row)
    base = base_url()
    phone = d["phone"] or d["phone_work"]
    return {
        "name": p["display_name"] or p["name"], "title": d["title"], "org": d["org"], "department": d["department"],
        "phone": phone, "phone_href": ("tel:" + re.sub(r"[^0-9+]", "", phone)) if phone else "",
        "email": d["email"] or d["email2"], "website": display_url(d["website"]), "website_href": d["website"],
        "url": links["link"], "short_url": display_url(links["link"]),
        "photo": base + links["photo"] if links["photo"] else "",
        "logo": base + links["logo"] if links["logo"] else "",
        "accent": d["accent"], "socials": [{"label": s["label"], "url": s["url"]} for s in p["socials"]],
        "premium": bool(row["premium"]),
    }


# The share page previews the email signature, which needs inline styles
# (email clients ignore style sheets). Scripts stay locked down.
CSP_SHARE = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
             "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")


@bp.get("/dashboard/p/<slug>/share")
@login_required
def share(slug: str):
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    premium = profile_premium(user, row)
    qr = {"slug": row["slug"], "url": urls(row)["url"], "name": row["data"].get("name", "") or row["label"],
          "premium": premium, "design": row["qr_design"] or {},
          "contact": contact_qr_text(visible_profile(row["data"], row["premium"]))}
    # After Premium ended, the custom address works until this day.
    until = row["premium_ended_at"] and row["premium_ended_at"] + timedelta(days=GRACE_DAYS)
    resp = make_response(render_template(
        "app/share.html", user=user, profile=card_view(row), card=card_data(row), card_designs=CARD_DESIGNS, qr=qr, premium=premium,
        saved_hidden=bool(row["qr_design"]) and not premium, signature=signature_data(row),
        wallet=google_wallet.offered_to(user["email"]), wallet_status=request.args.get("wallet", ""),
        address={"value": row["address"] or "", "prefix": display_url(base_url()) + "/p/", "min": MIN_LENGTH, "max": MAX_LENGTH,
                 "earlier": EARLIER_KEPT, "grace": GRACE_DAYS,
                 "until": until if until and until > datetime.now(timezone.utc) else None}))
    resp.headers["Content-Security-Policy"] = CSP_SHARE
    return resp


STATS_DAYS = 30


@bp.get("/dashboard/p/<slug>/stats")
@login_required
def statistics(slug: str):
    """Totals for everyone; the numbers per day are Premium."""
    user = current_user()
    row = repo.get_own_profile(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    premium = profile_premium(user, row)
    since = repo.daily_stats_since(db())
    days = repo.daily_stats(db(), row["id"], STATS_DAYS) if premium else []
    older = row["created_at"].astimezone(timezone.utc).date() < since       # it has views that aren't in the numbers per day
    chart_days = [{"day": d["day"].isoformat(), "views": d["views"] if d["day"] >= since else None,
                   "saves": d["saves"] if d["day"] >= since else None} for d in days]
    return render_template("app/stats.html", user=user, profile=card_view(row), premium=premium, days=days,
                           chart_days=chart_days, since=since, older=older, window=STATS_DAYS)


@bp.get("/dashboard/p/<slug>/card")
@bp.get("/dashboard/p/<slug>/qr")
@login_required
def old_share_pages(slug: str):
    if not SLUG_RE.match(slug):
        abort(404)
    tab = request.path.rsplit("/", 1)[1]
    return redirect("/dashboard/p/%s/share#%s" % (slug, tab))


# --------------------------------------------------------------------- API

def _label(value: Any) -> str:
    return check_text("label", "Profile name", normalize_text(value if isinstance(value, str) else ""),
                      LABEL_LIMIT, False)


def _logo(value: Any) -> bytes:
    return process_logo(value, "logo", 400, 200_000, label="The company logo")


def _saved(row: Dict[str, Any], status: int = 200):
    return jsonify(dict(urls(row), slug=row["slug"], has_photo=row["has_photo"], has_logo=row["has_logo"])), status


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
        logo = _logo(body.get("logo")) if body.get("logo") else None
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    try:
        row = repo.create_profile(db(), user["id"], user["plan_info"]["max_profiles"], label, data, photo, premium,
                                  logo)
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
        if body.get("logo"):
            logo = _logo(body.get("logo"))
        elif body.get("remove_logo") is True:
            logo = None
        else:
            logo = repo.KEEP_PHOTO
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    row = repo.update_profile(db(), user["id"], slug, label, data, premium, photo, logo)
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


@bp.put("/api/profiles/<slug>/address")
@api_login_required
def api_set_address(slug: str):
    user = current_user()
    if not SLUG_RE.match(slug) or not repo.get_own_profile(db(), user["id"], slug):
        return api_error("This profile does not exist.", 404)
    if not profile_premium(user):
        return api_error("Your own profile address is a Premium feature.", 403)
    body = request.get_json(silent=True)
    try:
        address = validate_address(body.get("address") if isinstance(body, dict) else None)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if limited("address", str(user["id"])):
        return api_error("Too many tries. Please try again later.", 429, "address")
    result = repo.set_address(db(), user["id"], slug, address)
    if result == "missing":
        return api_error("This profile does not exist.", 404)
    if result == "yours":
        return api_error("Another profile of yours uses this address. Remove it there first.", 409, "address")
    if result == "taken":
        return api_error("This address is already taken. Try another one, for example with your middle name or company.",
                         409, "address")
    current_app.logger.info("user %s: profile %s has the address %s", user["id"], slug, address)
    return jsonify(address=address, link="%s/p/%s" % (base_url(), address))


@bp.delete("/api/profiles/<slug>/address")
@api_login_required
def api_remove_address(slug: str):
    """Also on Basic: the owner may want the name to stop leading to them."""
    if not SLUG_RE.match(slug) or not repo.remove_address(db(), current_user()["id"], slug):
        return api_error("This profile does not exist.", 404)
    return jsonify(address="")


@bp.put("/api/profiles/<slug>/listed")
@api_login_required
def api_set_listed(slug: str):
    body = request.get_json(silent=True)
    listed = body.get("listed") if isinstance(body, dict) else None
    if not isinstance(listed, bool):
        return api_error("Invalid request.", 400)
    if not SLUG_RE.match(slug) or not repo.set_listed(db(), current_user()["id"], slug, listed):
        return api_error("This profile does not exist.", 404)
    return jsonify(listed=listed)


@bp.delete("/api/profiles/<slug>")
@api_login_required
def api_delete(slug: str):
    user = current_user()
    if not SLUG_RE.match(slug) or not repo.delete_profile(db(), user["id"], slug):
        return api_error("This profile does not exist.", 404)
    current_app.logger.info("user %s deleted profile %s", user["id"], slug)
    return jsonify(deleted=True)


# ------------------------------------------------------------------ public

def _vcard_text(row: Dict[str, Any], data: Dict[str, Any]) -> str:
    photo = repo.get_photo(db(), row["slug"]) if row["has_photo"] else None
    return profile_vcard(data, contact_photo(bytes(photo["photo"])) if photo else None, urls(row)["url"])


def _contact_response(row: Dict[str, Any], data: Dict[str, Any]) -> Response:
    """What Save contact opens. "inline" makes iPhone show the contact instead of downloading it."""
    resp = Response(_vcard_text(row, data))
    resp.headers["Content-Type"] = "text/vcard; charset=utf-8"
    resp.headers["Content-Disposition"] = 'inline; filename="%s.vcf"' % row["slug"]
    resp.headers["Cache-Control"] = "private, no-cache"
    return resp


def _vcard_response(row: Dict[str, Any], data: Dict[str, Any], download: bool) -> Response:
    resp = Response(_vcard_text(row, data), mimetype="text/x-vcard")
    resp.headers["Content-Type"] = VCARD_MIME
    name = file_slug(data["name"]) + ".vcf"
    resp.headers["Content-Disposition"] = "%s; filename=\"%s\"; filename*=UTF-8''%s" % (
        "attachment" if download else "inline", name, quote(name))
    resp.headers["Cache-Control"] = "private, no-cache"
    return resp


def _photo_response(slug: str, kind: str = "photo") -> Response:
    row = repo.get_photo(db(), slug) if kind == "photo" else repo.get_logo(db(), slug)
    if not row:
        abort(404)
    resp = Response(bytes(row[kind]), mimetype="image/jpeg" if kind == "photo" else "image/png")
    resp.set_etag("%s-%d" % (slug, int(row["updated_at"].timestamp())))
    if not row["listed"]:
        resp.headers["X-Robots-Tag"] = "noindex"
    resp.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if request.args.get("v")
                                     else "public, max-age=300")
    return resp.make_conditional(request)


# Programs that open links without a person: search engines, and the link previews of chat apps. (Cubot makes phones.)
BOT_RE = re.compile(r"(?<!cu)bot\b|crawl|spider|slurp|preview|facebookexternalhit|facebot|whatsapp/|embedly|curl/|wget/|headless", re.I)


def _count(row: Dict[str, Any], saved: bool = False) -> None:
    """Add a view or a saved contact to the statistics, if a visitor did it."""
    if (request.method != "GET" or BOT_RE.search(request.headers.get("User-Agent", ""))
            or "prefetch" in (request.headers.get("Sec-Purpose", "") + request.headers.get("Purpose", ""))):
        return
    viewer = current_user()
    if viewer and viewer["id"] == row["user_id"]:
        return
    # Some phones ask for the contact file twice. The address is only kept in memory, for some seconds.
    if saved and limited("save", "%s %s" % (row["id"], client_ip())):
        return
    repo.count_visit(db(), row["id"], saved)


@bp.get("/p/<path:name>")
def public_profile(name: str):
    if name.endswith("/contact.vcf"):
        slug, kind = name[:-12], "contact"
    elif name.endswith(".vcf"):
        slug, kind = name[:-4], "vcf"
    elif name.endswith("/photo.jpg"):
        slug, kind = name[:-10], "photo"
    elif name.endswith("/logo.png"):
        slug, kind = name[:-9], "logo"
    else:
        slug, kind = name, "page"
    if kind in ("photo", "logo"):
        return _photo_response(slug, kind) if SLUG_RE.match(slug) else abort(404)

    row = repo.get_public_profile(db(), slug) if SLUG_RE.match(slug) else None
    if not row:
        address = slug.lower()
        row = repo.get_profile_by_address(db(), address) if ADDRESS_RE.match(address) else None
        if not row:
            abort(404)
        if kind == "page" and slug != row["address"]:              # an earlier address, or typed with capitals
            resp = redirect("/p/" + row["address"])
            resp.headers["Cache-Control"] = "no-cache"
            return resp
    data = visible_profile(row["data"], row["premium"])
    _count(row, saved=kind != "page")
    if kind != "page":
        resp = (_contact_response(row, data) if kind == "contact"
                else _vcard_response(row, data, request.args.get("download") == "1"))
        resp.headers["X-Robots-Tag"] = "noindex"                   # the page is what should be found, not the file
        return resp
    return _profile_page(row, data)


def _search_data(row: Dict[str, Any], p: Dict[str, Any], links: Dict[str, str]) -> Dict[str, Any]:
    """The person described for search engines (schema.org). Phone, email and address are left to the page itself."""
    person = {"@type": "Person", "name": p["name"], "jobTitle": p["title"], "description": p["bio"],
              "image": base_url() + links["photo"] if links["photo"] else "",
              "worksFor": {"@type": "Organization", "name": p["company"]} if p["company"] else None,
              "sameAs": [s["url"] for s in p["socials"]]}
    return {"@context": "https://schema.org", "@type": "ProfilePage", "url": links["link"],
            "dateCreated": row["created_at"].isoformat(), "dateModified": row["updated_at"].isoformat(),
            "mainEntity": {k: v for k, v in person.items() if v}}


def _profile_page(row: Dict[str, Any], data: Dict[str, Any], preview: str = "") -> Response:
    links, p = urls(row), present(data)
    listed = row["listed"] and not preview
    resp = Response(render_template("profile.html", p=p, links=links, branding=not row["premium"], preview=preview,
                                    vcf_name=file_slug(data["name"]) + ".vcf", listed=listed,
                                    search_data=_search_data(row, p, links) if listed else None,
                                    share_token=contacts.form_token(row["slug"]) if row["share_back"] else "",
                                    photo_abs=base_url() + links["photo"] if links["photo"] else ""))
    resp.headers["Content-Security-Policy"] = CSP_PROFILE % ("'self'" if row["share_back"] else "'none'")
    resp.headers["Cache-Control"] = "private, no-cache"           # each visit is counted: never from a shared cache
    return resp
