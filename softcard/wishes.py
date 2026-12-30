"""Wish cards (plan X): a private wish for one person, shared as a link, live for 7 days.

  GET    /dashboard/wishes                    the owner's wish cards
  GET    /dashboard/wishes/new                the creator, with a live preview
  GET    /dashboard/wishes/<code>             the same creator for a wish card already made, with its link
  GET    /dashboard/wishes/<code>/photo.jpg   its photo, for the owner (also after it ended)
  POST   /api/wishes                          create {occasion, to, relation, greeting, message, sender, number,
                                              palette, cover} -> {code, page, link}
  PUT    /api/wishes/<code>                   change it (same fields), as often as the owner likes while it's live
  PUT    /api/wishes/<code>/photo             {photo: data URL, or "" to remove it}
  PUT    /api/wishes/<code>/preview           the link preview picture {jpeg: data URL, 1200 x 630}, made in the browser
  DELETE /api/wishes/<code>                   delete it and its photo
  GET    /w/<code>                            the wish card (what the link opens); never in search engines
  GET    /w/<code>/photo.jpg                  its photo, while it's live
  GET    /w/<code>/preview.jpg                its link preview picture, while it's live

Plans: on Basic and during the trial a new wish card costs a credit (usage.COSTS); deleting it doesn't give the
credit back. Premium has no limit. Every wish card ends WISH_DAYS after it was made, on every plan, and changing it
doesn't move the end. KEEP_DAYS after the end it's deleted with its photo (forget_old, hourly). No Softcard branding
on the page, on any plan.
"""

import base64
import io
import re
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from flask import Blueprint, Flask, Response, abort, current_app, jsonify, render_template, request
from PIL import Image

from . import repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .events import base_url
from .photo import process_invite_photo
from .profiles import BOT_RE
from .validation import ValidationError
from .wish_occasions import COVERS, OCCASIONS, PALETTES, RELATIONS, SCENES, occasion, ordinal, picker

bp = Blueprint("wishes", __name__)

WISH_DAYS = usage.FIXED_DAYS["wish"]
KEEP_DAYS = 30
CLEANUP_EVERY = 3600
CODE_RE = re.compile(r"^[a-z0-9]{12}$")
LIMITS = {"to": 60, "greeting": 90, "message": 600, "sender": 60, "number": 3}
NUMBER_MAX = 150
PREVIEW_SIZE = (1200, 630)
PREVIEW_MAX = 600_000
CSP_WISH = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; "
            "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")


# ------------------------------------------------------------- the data

def state(w: Dict[str, Any], now: Optional[datetime] = None) -> str:
    return "ended" if w["ends_at"] <= (now or datetime.now(timezone.utc)) else "live"


def urls(w: Dict[str, Any]) -> Dict[str, str]:
    code = w["code"]
    return {"link": "%s/w/%s" % (base_url(), code), "path": "/w/" + code, "page": "/dashboard/wishes/" + code}


def card(w: Dict[str, Any], owner: bool = False) -> Dict[str, Any]:
    """What js/wish.js draws: the words, the occasion's scene and the palette's colours."""
    o, c = occasion(w["occasion"]), w["content"]
    palette = w["palette"] if w["palette"] in o["palettes"] else o["palettes"][0]
    photo = ""
    if w["has_photo"]:
        stamp = int(w["updated_at"].timestamp())
        photo = ("/dashboard/wishes/%s/photo.jpg?v=%d" if owner else "/w/%s/photo.jpg?v=%d") % (w["code"], stamp)
    return {"occasion": w["occasion"] if w["occasion"] in OCCASIONS else "wish", "scene": o["scene"], "symbol": o["symbol"],
            "cover": o["cover"] if w["cover"] == "own" else "envelope", "title": o["title"], "palette": PALETTES[palette],
            "to": c.get("to", ""), "greeting": c.get("greeting", ""), "message": c.get("message", ""),
            "sender": c.get("sender", ""), "number": c.get("number") or "", "number_kind": o.get("number", ""), "photo": photo}


def view(w: Dict[str, Any]) -> Dict[str, Any]:
    o = occasion(w["occasion"])
    ends = w["ends_at"].astimezone(timezone.utc)
    return dict(w, **urls(w), state=state(w), occasion_name=o["name"], to=w["content"].get("to", ""),
                ends_text="%d %s" % (ends.day, ends.strftime("%B")))


def _text(body: Dict[str, Any], key: str, label: str, required: bool = False) -> str:
    value = body.get(key, "")
    if not isinstance(value, str):
        raise ValidationError("%s is not valid." % label, key)
    value = value.replace("\r\n", "\n").strip()
    value = re.sub(r"\n{3,}", "\n\n", value) if key == "message" else " ".join(value.split())
    if required and not value:
        raise ValidationError("%s is required." % label, key)
    if len(value) > LIMITS[key]:
        raise ValidationError("%s can be at most %d characters." % (label, LIMITS[key]), key)
    return value


def validate(body: Dict[str, Any]) -> Dict[str, Any]:
    key = body.get("occasion")
    if key not in OCCASIONS:
        raise ValidationError("Choose the occasion.", "occasion")
    o = OCCASIONS[key]
    number = body.get("number", "")
    number = str(number).strip() if isinstance(number, (str, int)) and not isinstance(number, bool) else None
    if number is None or (number and (not number.isdecimal() or not 1 <= int(number) <= NUMBER_MAX)) or (number and not o.get("number")):
        raise ValidationError("The number must be a whole number from 1 to %d." % NUMBER_MAX, "number")
    relation = body.get("relation", "")
    content = {"to": _text(body, "to", "The name", True), "relation": relation if relation in RELATIONS else "",
               "greeting": _text(body, "greeting", "The greeting"), "message": _text(body, "message", "The message", True),
               "sender": _text(body, "sender", "Your name", True), "number": int(number) if number else None}
    if not content["greeting"]:
        content["greeting"] = default_greeting(key, content["to"], content["number"])
    palette = body.get("palette")
    return {"occasion": key, "palette": palette if palette in o["palettes"] else o["palettes"][0],
            "cover": "envelope" if body.get("cover") == "envelope" else "own", "content": content}


def default_greeting(key: str, name: str, number: Optional[int]) -> str:
    o = OCCASIONS[key]
    text = o["greeting_number"] if number and o.get("greeting_number") else o["greeting"]
    years = "%d year%s" % (number, "" if number == 1 else "s") if number else ""
    return text.replace("{name}", name).replace("{nth}", ordinal(number) if number else "").replace("{years}", years)


def _sender_name(user: Dict[str, Any]) -> str:
    """The name on the account's first profile, to fill in "From"."""
    row = db().one("SELECT data->>'name' AS name FROM profiles WHERE user_id = %s ORDER BY id LIMIT 1", (user["id"],))
    return ((row or {}).get("name") or "")[:LIMITS["sender"]]


def creator_config(user: Dict[str, Any], w: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The occasions, palettes and the saved wish card, for js/wish-edit.js."""
    today = datetime.now(timezone.utc).date()
    occasions = {k: {"group": o["group"], "name": o["name"], "words": o["words"], "scene": o["scene"], "symbol": o["symbol"],
                     "cover": o["cover"], "palettes": o["palettes"], "greeting": o["greeting"],
                     "greeting_number": o.get("greeting_number", ""), "number": o.get("number", ""), "title": o["title"],
                     "messages": o["messages"],
                     "date": next((d.isoformat() for d in o.get("dates") or [] if d >= today), "")}
                 for k, o in OCCASIONS.items()}
    saved = None
    if w:
        saved = dict(w["content"], occasion=w["occasion"] if w["occasion"] in OCCASIONS else "wish", palette=w["palette"],
                     cover=w["cover"], code=w["code"], photo=card(w, owner=True)["photo"], state=state(w))
    return {"occasions": occasions, "groups": picker(today), "palettes": PALETTES, "relations": RELATIONS,
            "limits": LIMITS, "number_max": NUMBER_MAX, "sender": _sender_name(user), "wish": saved}


# ------------------------------------------------------------- the owner's pages

def _own(code: str) -> Dict[str, Any]:
    w = repo.get_own_wish(db(), current_user()["id"], code) if CODE_RE.match(code) else None
    if not w:
        abort(404)
    return w


@bp.get("/dashboard/wishes")
@login_required
def list_page():
    user = current_user()
    rows = repo.list_wishes(db(), user["id"])
    symbols = {w["code"]: {"symbol": c["symbol"], "palette": c["palette"]} for w in rows for c in [card(w)]}
    return render_template("app/wishes.html", user=user, items=[view(w) for w in rows], quota=usage.for_new(user, "wish"),
                           keep_days=KEEP_DAYS, days=WISH_DAYS, symbols=symbols)


@bp.get("/dashboard/wishes/new")
@login_required
def new_page():
    user = current_user()
    return render_template("app/wish_edit.html", user=user, w=None, quota=usage.for_new(user, "wish"),
                           config=creator_config(user, None), days=WISH_DAYS, relations=RELATIONS)


@bp.get("/dashboard/wishes/<code>")
@login_required
def edit_page(code: str):
    user = current_user()
    w = _own(code)
    return render_template("app/wish_edit.html", user=user, w=view(w), quota=usage.for_new(user, "wish"),
                           config=creator_config(user, w), days=WISH_DAYS, relations=RELATIONS)


@bp.get("/dashboard/wishes/<code>/photo.jpg")
@login_required
def own_photo(code: str):
    photo = repo.wish_picture(db(), code, "photo", current_user()["id"]) if CODE_RE.match(code) else None
    if photo is None:
        abort(404)
    resp = Response(photo, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp


# ------------------------------------------------------------- the API

def _body() -> Optional[Dict[str, Any]]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


@bp.post("/api/wishes")
@api_login_required
def api_create():
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    try:
        d = validate(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    try:
        w = repo.create_wish(db(), user["id"], usage.cost(user, "wish"), usage.free_credits(), d, WISH_DAYS)
    except repo.QuotaReached:
        return api_error(usage.no_credits(user, "wish"), 403)
    current_app.logger.info("user %s created wish card %s", user["id"], w["code"])
    return jsonify(code=w["code"], page=urls(w)["page"], link=urls(w)["link"]), 201


@bp.put("/api/wishes/<code>")
@api_login_required
def api_update(code: str):
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    w = repo.get_own_wish(db(), user["id"], code) if CODE_RE.match(code) else None
    if not w:
        return api_error("This wish card does not exist.", 404)
    if state(w) == "ended":
        return api_error("This wish card has ended, so it can't be changed.", 403)
    try:
        d = validate(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    w = repo.update_wish(db(), user["id"], code, d)
    if not w:
        return api_error("This wish card has ended, so it can't be changed.", 403)
    return jsonify(code=code, page=urls(w)["page"], link=urls(w)["link"])


def _live_own(code: str) -> Any:
    w = repo.get_own_wish(db(), current_user()["id"], code) if CODE_RE.match(code) else None
    if not w:
        return api_error("This wish card does not exist.", 404)
    if state(w) == "ended":
        return api_error("This wish card has ended, so it can't be changed.", 403)
    return w


@bp.put("/api/wishes/<code>/photo")
@api_login_required
def api_photo(code: str):
    user = current_user()
    w = _live_own(code)
    if not isinstance(w, dict):
        return w
    value = (_body() or {}).get("photo")
    if value == "":
        repo.set_wish_picture(db(), user["id"], code, "photo", None)
        return jsonify(photo="")
    if limited("invite_photo", str(user["id"])):
        return api_error("Too many photos at once. Please try again later.", 429)
    try:
        photo = process_invite_photo(value)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    repo.set_wish_picture(db(), user["id"], code, "photo", photo)
    return jsonify(photo=card(repo.get_own_wish(db(), user["id"], code), owner=True)["photo"])


@bp.put("/api/wishes/<code>/preview")
@api_login_required
def api_preview(code: str):
    user = current_user()
    w = _live_own(code)
    if not isinstance(w, dict):
        return w
    data_url, prefix = (_body() or {}).get("jpeg"), "data:image/jpeg;base64,"
    image = None
    if isinstance(data_url, str) and data_url.startswith(prefix) and len(data_url) <= PREVIEW_MAX * 4 // 3 + 64:
        try:
            image = Image.open(io.BytesIO(base64.b64decode(data_url[len(prefix):], validate=True)))
            image = image if image.format == "JPEG" else None
            if image:
                image.load()
        except Exception:  # noqa: BLE001 - any bad picture is the same answer
            image = None
    if not image or image.size != PREVIEW_SIZE:
        return api_error("The picture is not valid.", 400)
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    repo.set_wish_picture(db(), user["id"], code, "preview", out.getvalue())
    return jsonify(saved=True)


@bp.delete("/api/wishes/<code>")
@api_login_required
def api_delete(code: str):
    user = current_user()
    if not CODE_RE.match(code) or not repo.delete_wish(db(), user["id"], code):
        return api_error("This wish card does not exist.", 404)
    current_app.logger.info("user %s deleted wish card %s", user["id"], code)
    return jsonify(deleted=True)


# ------------------------------------------------------------- the page the link opens

def _private(resp: Response) -> Response:
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "private, no-cache"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = CSP_WISH
    return resp


def _visitor(w: Dict[str, Any]) -> bool:
    """A person, not a program (link previews), and not the owner."""
    if BOT_RE.search(request.headers.get("User-Agent", "")) or \
            "prefetch" in (request.headers.get("Sec-Purpose", "") + request.headers.get("Purpose", "")):
        return False
    viewer = current_user()
    return not (viewer and viewer["id"] == w["user_id"])


@bp.get("/w/<code>")
def public_wish(code: str):
    w = repo.get_public_wish(db(), code) if CODE_RE.match(code) else None
    if not w:
        abort(404)
    o = occasion(w["occasion"])
    fallback = base_url() + "/assets/images/wishes/%s.jpg" % o["scene"]
    data = card(w)
    if state(w) == "ended":
        key = next(k for k, p in PALETTES.items() if p is data["palette"])
        resp = Response(render_template("wish_ended.html", palette=data["palette"], palette_key=key, scene=data["scene"],
                                        og_image=fallback, days=WISH_DAYS))
        return _private(resp)
    if _visitor(w) and not limited("wish_open", "%s %s" % (code, client_ip())):
        repo.count_wish_open(db(), w["id"])
    og_image = base_url() + "/w/%s/preview.jpg?v=%d" % (code, int(w["updated_at"].timestamp())) if w["has_preview"] else fallback
    resp = Response(render_template("wish.html", w=data, og_title="%s for %s" % (o["title"], data["to"]),
                                    description="Open it to see your wish from %s" % data["sender"], og_image=og_image))
    return _private(resp)


@bp.get("/w/palettes.css")
def palettes_css():
    """The palettes as classes, for the page of an ended wish card (it has no script)."""
    css = "".join(".wish-pal-%s{--w-bg:%s;--w-bg2:%s;--w-ink:%s;--w-a1:%s;--w-a2:%s;--w-a3:%s;--w-paper:%s}\n"
                  % (k, p["bg"], p["bg2"], p["ink"], p["a1"], p["a2"], p["a3"], p["paper"]) for k, p in PALETTES.items())
    resp = Response(css, mimetype="text/css")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


def _public_picture(code: str, column: str) -> Response:
    data = repo.wish_picture(db(), code, column) if CODE_RE.match(code) else None
    if data is None:
        abort(404)
    resp = Response(data, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


@bp.get("/w/<code>/photo.jpg")
def public_photo(code: str):
    return _public_picture(code, "photo")


@bp.get("/w/<code>/preview.jpg")
def public_preview(code: str):
    return _public_picture(code, "preview")


# ------------------------------------------------------------- cleaning up

def forget_old() -> int:
    removed = repo.forget_old_wishes(db(), KEEP_DAYS)
    if removed:
        current_app.logger.info("deleted %d wish cards that ended more than %d days ago", removed, KEEP_DAYS)
    return removed


def start(app: Flask) -> None:
    """Delete old wish cards every hour."""
    def loop() -> None:
        while not stop.wait(CLEANUP_EVERY):
            try:
                with app.app_context():
                    forget_old()
            except Exception:
                app.logger.exception("could not delete old wish cards")

    stop = threading.Event()
    threading.Thread(target=loop, name="wish-cards", daemon=True).start()


assert set(o["scene"] for o in OCCASIONS.values()) <= set(SCENES)
assert set(o["cover"] for o in OCCASIONS.values()) <= set(COVERS)
