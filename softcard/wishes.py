"""Wish cards (plan X): a private wish for one person, shared as a link, live for 7 days.

  GET    /dashboard/wishes                    the owner's wish cards
  GET    /dashboard/wishes/new                the creator, with a live preview
  GET    /dashboard/wishes/<code>             the same creator for a wish card already made, with its link
  POST   /api/wishes                          create {occasion, design, theme, to, relation, greeting, message,
                                              sender, number} -> {code, page, link}
  PUT    /api/wishes/<code>                   change it (same fields), as often as the owner likes while it's live
  PUT    /api/wishes/<code>/preview           the link preview picture {jpeg: data URL, 1200 x 630, under 300 KB},
                                              made in the browser from the same drawing as the card
  DELETE /api/wishes/<code>                   delete it
  GET    /w/<code>                            the wish card (what the link opens); never in search engines
  GET    /w/<code>/preview.jpg                its link preview picture, while it's live
  GET    /w/themes.css                        the themes' colours as classes, for the page around the card

Plans: on Basic and during the trial a new wish card costs a credit (usage.COSTS); deleting it doesn't give the
credit back. Premium has no limit. Every wish card ends WISH_DAYS after it was made, on every plan, and changing it
doesn't move the end. KEEP_DAYS after the end it's deleted (forget_old, hourly). No Softcard branding on the page,
on any plan.

The card is a motion poster (wish_designs.py, js/wish-poster.js). The link preview is a picture of the whole card
(names and message too: the person knows who sent the link) with the greeting as its title, and nothing else.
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
from .profiles import BOT_RE
from .validation import ValidationError
from .wish_designs import DESIGNS, art_for, for_page, swatch
from .wish_occasions import OCCASIONS, RELATIONS, occasion, ordinal, picker

bp = Blueprint("wishes", __name__)

WISH_DAYS = usage.FIXED_DAYS["wish"]
KEEP_DAYS = 30
CLEANUP_EVERY = 3600
CODE_RE = re.compile(r"^[a-z0-9]{12}$")
LIMITS = {"to": 60, "greeting": 60, "message": 240, "sender": 60, "number": 4}
NUMBER_RANGE = {"age": (1, 150), "years": (1, 150), "year": (1900, 2100)}
PREVIEW_SIZE = (1200, 630)
PREVIEW_MAX = 300_000
CSP_WISH = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; "
            "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")


# ------------------------------------------------------------- the data

def state(w: Dict[str, Any], now: Optional[datetime] = None) -> str:
    return "ended" if w["ends_at"] <= (now or datetime.now(timezone.utc)) else "live"


def urls(w: Dict[str, Any]) -> Dict[str, str]:
    code = w["code"]
    return {"link": "%s/w/%s" % (base_url(), code), "path": "/w/" + code, "page": "/dashboard/wishes/" + code}


def art_urls(keys: Any) -> Dict[str, str]:
    asset = current_app.extensions["softcard.asset"]
    return {n: asset("images/wish-art/%s.webp" % n) for k in keys for n in DESIGNS[k]["art"]}


def design_of(w: Dict[str, Any]) -> str:
    """The wish card's design: an unknown key (or an older card without one) is its occasion's first design."""
    o = occasion(w["occasion"])
    return w.get("design") if w.get("design") in o["designs"] else o["designs"][0]


def theme_of(w: Dict[str, Any], design: str) -> int:
    t = w.get("theme") or 0
    return t if 0 <= t < len(DESIGNS[design]["themes"]) else 0


def card(w: Dict[str, Any]) -> Dict[str, Any]:
    """What js/wish.js draws: the design, its theme and the words."""
    c, key = w["content"], design_of(w)
    number = c.get("number") or ""
    asset = current_app.extensions["softcard.asset"]
    d = dict(for_page(key), urls={n: asset("images/wish-art/%s.webp" % n) for n in art_for(key, {"number": str(number)})})
    return {"design": d, "theme": theme_of(w, key),
            "values": {"greeting": c.get("greeting", ""), "to": c.get("to", ""), "message": c.get("message", ""),
                       "sender": c.get("sender", ""), "number": str(number)}}


def view(w: Dict[str, Any]) -> Dict[str, Any]:
    o = occasion(w["occasion"])
    ends = w["ends_at"].astimezone(timezone.utc)
    return dict(w, **urls(w), state=state(w), occasion_name=o["name"], to=w["content"].get("to", ""),
                ends_text="%d %s" % (ends.day, ends.strftime("%B")))


def default_year(today: Optional[datetime] = None) -> int:
    """The year a New Year card shows: this year, or next year from December."""
    now = today or datetime.now(timezone.utc)
    return now.year + 1 if now.month == 12 else now.year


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
    kind = o.get("number", "")
    number = body.get("number", "")
    number = str(number).strip() if isinstance(number, (str, int)) and not isinstance(number, bool) else None
    low, high = NUMBER_RANGE.get(kind, (1, 150))
    if number is None or (number and (not kind or not number.isdecimal() or not low <= int(number) <= high)):
        raise ValidationError("The number must be a whole number from %d to %d." % (low, high), "number")
    relation = body.get("relation", "")
    content = {"to": _text(body, "to", "The name"), "relation": relation if relation in RELATIONS else "",
               "greeting": _text(body, "greeting", "The greeting"), "message": _text(body, "message", "The message", True),
               "sender": _text(body, "sender", "Your name", True), "number": int(number) if number else None}
    if kind == "year" and not content["number"]:
        content["number"] = default_year()
    if not content["greeting"]:
        content["greeting"] = default_greeting(key, content["number"])
    design = body.get("design") if body.get("design") in o["designs"] else o["designs"][0]
    theme = body.get("theme")
    theme = theme if isinstance(theme, int) and not isinstance(theme, bool) and 0 <= theme < len(DESIGNS[design]["themes"]) else 0
    return {"occasion": key, "design": design, "theme": theme, "content": content}


def default_greeting(key: str, number: Optional[int]) -> str:
    o = OCCASIONS[key]
    text = o["greeting_number"] if number and o.get("greeting_number") else o["greeting"]
    years = "%d Year%s" % (number, "" if number == 1 else "s") if number else ""
    return text.replace("{nth}", ordinal(number) if number else "").replace("{years}", years)


def _sender_name(user: Dict[str, Any]) -> str:
    """The name on the account's first profile, to fill in "From"."""
    row = db().one("SELECT data->>'name' AS name FROM profiles WHERE user_id = %s ORDER BY id LIMIT 1", (user["id"],))
    return ((row or {}).get("name") or "")[:LIMITS["sender"]]


def creator_config(user: Dict[str, Any], w: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The occasions, designs and the saved wish card, for js/wish-edit.js."""
    today = datetime.now(timezone.utc).date()
    occasions = {k: {"group": o["group"], "name": o["name"], "words": o["words"], "symbol": o["symbol"],
                     "swatch": swatch(o["designs"][0]), "designs": o["designs"], "greeting": o["greeting"],
                     "greeting_number": o.get("greeting_number", ""), "number": o.get("number", ""),
                     "messages": o["messages"],
                     "date": next((d.isoformat() for d in o.get("dates") or [] if d >= today), "")}
                 for k, o in OCCASIONS.items()}
    designs = {k: dict(for_page(k), name=d["name"], special=d["special"], urls=art_urls([k])) for k, d in DESIGNS.items()}
    saved = None
    if w:
        key = design_of(w)
        saved = dict(w["content"], occasion=w["occasion"] if w["occasion"] in OCCASIONS else "wish", design=key,
                     theme=theme_of(w, key), code=w["code"], state=state(w))
    return {"occasions": occasions, "designs": designs, "groups": picker(today), "relations": RELATIONS,
            "limits": LIMITS, "ranges": NUMBER_RANGE, "year": default_year(), "sender": _sender_name(user), "wish": saved}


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
    symbols = {w["code"]: {"symbol": occasion(w["occasion"])["symbol"], "swatch": swatch(design_of(w), theme_of(w, design_of(w)))}
               for w in rows}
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


@bp.put("/api/wishes/<code>/preview")
@api_login_required
def api_preview(code: str):
    user = current_user()
    w = _live_own(code)
    if not isinstance(w, dict):
        return w
    data_url, prefix = (_body() or {}).get("jpeg"), "data:image/jpeg;base64,"
    image = None
    if isinstance(data_url, str) and data_url.startswith(prefix) and len(data_url) <= PREVIEW_MAX * 4 // 3 + 8:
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
    image.convert("RGB").save(out, "JPEG", quality=85, optimize=True, progressive=True)
    repo.set_wish_preview(db(), user["id"], code, out.getvalue())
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
    o, key = occasion(w["occasion"]), design_of(w)
    theme = theme_of(w, key)
    fallback = base_url() + current_app.extensions["softcard.asset"]("images/wishes/%s.jpg" % key)
    if state(w) == "ended":
        resp = Response(render_template("wish_ended.html", theme_class="wt-%s-%d" % (key, theme), symbol=o["symbol"],
                                        og_image=fallback, days=WISH_DAYS))
        return _private(resp)
    if _visitor(w) and not limited("wish_open", "%s %s" % (code, client_ip())):
        repo.count_wish_open(db(), w["id"])
    og_image = base_url() + "/w/%s/preview.jpg?v=%d" % (code, int(w["updated_at"].timestamp() * 1000)) if w["has_preview"] else fallback
    data = card(w)
    resp = Response(render_template("wish.html", w=data, theme_class="wt-%s-%d" % (key, theme), og_title=data["values"]["greeting"] or o["title"],
                                    og_image=og_image,
                                    art=[data["design"]["urls"][n] for n in art_for(key, data["values"])]))
    return _private(resp)


@bp.get("/w/themes.css")
def themes_css():
    """Every theme's colours as a class (.wt-<design>-<n>), for the page around the card and the ended page."""
    css = "".join(".wt-%s-%d{%s}\n" % (k, i, ";".join("--w-%s:%s" % kv for kv in swatch(k, i).items()))
                  for k, d in DESIGNS.items() for i in range(len(d["themes"])))
    resp = Response(css, mimetype="text/css")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@bp.get("/w/<code>/preview.jpg")
def public_preview(code: str):
    data = repo.wish_preview(db(), code) if CODE_RE.match(code) else None
    if data is None:
        abort(404)
    resp = Response(data, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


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


assert all(len(o["designs"]) >= 3 and set(o["designs"]) <= set(DESIGNS) for o in OCCASIONS.values())
