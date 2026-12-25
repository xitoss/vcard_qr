"""Invitations: a live invitation that tells its story as the guest scrolls; guests reply without an account.

  GET    /dashboard/invitations                       the owner's invitations, and how many of the plan's are used
  GET    /dashboard/invitations/new                   choose the type
  GET    /dashboard/invitations/new/<kind>            the form for a new invitation of that type
  GET    /dashboard/invitations/<slug>                one invitation: link, QR code, preview, design and the replies
  GET    /dashboard/invitations/<slug>/edit           form to change it (invitation_edits times)
  GET    /dashboard/invitations/<slug>/replies.xlsx   the replies as a spreadsheet (Premium)
  GET    /dashboard/invitations/photos/<key>.jpg      one of the owner's photos, also before it is saved
  POST   /api/invitations/photos                      upload a photo {photo} -> {key, url}; used by the form
  POST   /api/invitations                             create {kind, intro, message, starts, ends, closes, utc_offset,
                                                              venue, address, closing, palette} plus the type's own:
                                                              wedding {names, photo, story, programme}, engagement
                                                              {names, photo}, birthday {name, age, photos}
  PUT    /api/invitations/<slug>                      change the details (same fields, without kind)
  PUT    /api/invitations/<slug>/design               {palette, scenes}; not counted as a change
  PUT    /api/invitations/<slug>/notify               email the owner about replies? {on}
  PUT    /api/invitations/<slug>/replies              can guests reply? {on}
  DELETE /api/invitations/<slug>                      delete the invitation, its photos and replies
  DELETE /api/invitations/<slug>/replies/<id>         remove one reply
  GET    /i/<slug>                                    the invitation (what the link and QR code open); never in search engines
  GET    /i/<slug>/p/<key>.jpg                        one of its photos
  POST   /api/i/<slug>/reply                          reply {name, coming, people, message, token}

Plans: Basic may create the plan's invitation_quota (1) in total; deleting one doesn't give it back. Premium has no
limit. Every invitation's details can be changed invitation_edits times. The design (palette, the order of the scenes
in the middle, hidden scenes) can be changed any time. "Made with Softcard" is shown on Basic invitations only.

After ends_at the page only says that the invitation has ended. KEEP_DAYS later the replies and photos are deleted
(forget_old, hourly in the background); the invitation keeps how many people came.

Against spam, as for events: a signed form token that is neither too new nor too old, a field that only programs
fill in, links are refused in messages, and limits per visitor and per invitation.
"""

import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from flask import Blueprint, Flask, Response, abort, current_app, jsonify, redirect, render_template, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from . import repo
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .contacts import LINK_RE
from .events import _input_value, _local, _offset_label, _parse_local, base_url
from .mailer import send_email
from .photo import process_invite_photo
from .spreadsheet import MIME, xlsx
from .validation import ValidationError, check_text, normalize_text, validate_multiline

bp = Blueprint("invitations", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
KEY_RE = re.compile(r"^[0-9a-f]{16}$")
NAME_LIMIT, INTRO_LIMIT, MESSAGE_LIMIT, CLOSING_LIMIT = 60, 120, 500, 300
STORY_MAX, STORY_DATE_LIMIT, STORY_TEXT_LIMIT = 6, 40, 160
PRINTS_MAX, CAPTION_LIMIT = 6, 80     # birthday photos
AGE_MAX = 130
PROGRAMME_MAX, PROGRAMME_TIME_LIMIT, PROGRAMME_TITLE_LIMIT = 8, 20, 80
VENUE_LIMIT, ADDRESS_LIMIT = 120, 200
GUEST_NAME_LIMIT, GUEST_MESSAGE_LIMIT = 80, 300
PEOPLE_MAX = 10
REPLIES_KEPT_MAX = 5000            # per invitation, against abuse
KEEP_DAYS = 90
FORM_MIN_SECONDS, FORM_MAX_SECONDS = 2, 24 * 3600
CLEANUP_EVERY = 3600
# The owner's page shows the invitation in a phone-shaped frame, so it may be framed by our own pages.
CSP_INVITE = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
              "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")

# The types. The ones not built yet are shown as "coming soon" when choosing.
KINDS = {
    "wedding": {"name": "Wedding", "ready": True, "icon": "heart",
                "about": "Names, your story, the programme and the place, in 9 scenes."},
    "engagement": {"name": "Engagement / Save the date", "ready": True, "icon": "heart",
                   "about": "A short invitation: rings, your names, a photo and the date."},
    "birthday": {"name": "Birthday", "ready": True, "icon": "star",
                 "about": "Balloons, photos and candles."},
    "house_party": {"name": "House party", "ready": False, "about": "A warm evening at home, or a housewarming."},
    "business": {"name": "Business", "ready": False, "about": "An opening, a visit or a get-together."},
}
COUPLE_KINDS = ("wedding", "engagement")

# The scenes of each type, in order. The ones in the middle can be hidden or moved; the first and last ones stay.
SCENES = {
    "wedding": {
        "first": ["cover", "names"],
        "middle": ["photo", "story", "date", "programme", "place"],
        "last": ["reply", "closing"],
        "names": {"cover": "Cover", "names": "Names", "photo": "Couple photo", "story": "Our story", "date": "The date",
                  "programme": "Programme", "place": "Place", "reply": "Reply", "closing": "Closing"},
    },
    "engagement": {
        "first": ["cover", "names"],
        "middle": ["photo", "date", "place"],
        "last": ["closing"],
        "names": {"cover": "Cover", "names": "Names", "photo": "Photo and message", "date": "The date", "place": "Place",
                  "closing": "Closing"},
    },
    "birthday": {
        "first": ["cover"],
        "middle": ["age", "photos", "date", "place"],
        "last": ["closing"],
        "names": {"cover": "Cover", "age": "The big number", "photos": "Photos", "date": "Cake and date", "place": "Place",
                  "closing": "Closing"},
    },
}
PALETTES = {
    "wedding": {"blush": "Blush", "sage": "Sage", "midnight": "Midnight"},
    "engagement": {"rosegold": "Rose gold", "champagne": "Champagne", "emerald": "Emerald"},
    "birthday": {"confetti": "Confetti", "pastel": "Pastel", "party": "Party night"},
}
DEFAULT_TEXT = {
    "wedding": {"intro": "Together with their families", "closing": "Thank you. We can't wait to celebrate with you.",
                "message": "We would love you to be with us."},
    "engagement": {"intro": "Save the date", "closing": "Thank you. We can't wait to celebrate with you.",
                   "message": "We're engaged, and we would love to celebrate with you."},
    "birthday": {"intro": "You're invited to", "closing": "Thank you! See you at the party.",
                 "message": "Come and celebrate with me."},
}
PREVIEW_IMAGES = {"wedding": "wedding-preview.jpg", "engagement": "engagement-preview.jpg", "birthday": "birthday-preview.jpg"}


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="invitation-reply")


# ------------------------------------------------------------- the state

def state(inv: Dict[str, Any], now: Optional[datetime] = None) -> str:
    """open (guests can reply), closed (replies have closed or are switched off) or ended (the page shows nothing)."""
    now = now or datetime.now(timezone.utc)
    if inv["ends_at"] <= now:
        return "ended"
    if not inv["replies_on"] or (inv["closes_at"] or inv["starts_at"]) <= now:
        return "closed"
    return "open"


def quota(user: Dict[str, Any]) -> Dict[str, Any]:
    """How many invitations the account may still create (left None = no limit)."""
    total = user["plan_info"]["invitation_quota"]
    used = repo.invitations_created(db(), user["id"])
    return {"total": total, "used": used, "left": None if total is None else max(0, total - used)}


def urls(inv: Dict[str, Any]) -> Dict[str, str]:
    slug = inv["slug"]
    return {
        "link": "%s/i/%s" % (base_url(), slug),
        "path": "/i/" + slug,
        "page": "/dashboard/invitations/" + slug,
        "edit": "/dashboard/invitations/%s/edit" % slug,
        "xlsx": "/dashboard/invitations/%s/replies.xlsx" % slug,
    }


def when_parts(inv: Dict[str, Any]) -> Dict[str, str]:
    """The date and time in the owner's time, in pieces for the date scene."""
    start = _local(inv["starts_at"], inv["utc_offset"])
    return {"weekday": start.strftime("%A"), "day": str(start.day), "month": start.strftime("%B"), "year": str(start.year),
            "time": start.strftime("%H:%M"), "zone": _offset_label(inv["utc_offset"]),
            "text": "%s %d %s %d, %s" % (start.strftime("%A"), start.day, start.strftime("%B"), start.year, start.strftime("%H:%M"))}


def palette_of(inv: Dict[str, Any]) -> str:
    choices = PALETTES[inv["kind"]]
    return inv["palette"] if inv["palette"] in choices else next(iter(choices))


def scene_order(inv: Dict[str, Any]) -> List[str]:
    """The middle scenes the owner shows, in their order."""
    middle = SCENES[inv["kind"]]["middle"]
    chosen = inv["scenes"] if isinstance(inv["scenes"], list) else middle
    return [s for s in chosen if s in middle]


def scenes_shown(inv: Dict[str, Any]) -> List[str]:
    """Every scene of the page, in order, without those that have nothing to show."""
    c = inv["content"]
    empty = {"story": not c.get("story"), "programme": not c.get("programme"), "photos": not c.get("photos"),
             "place": not (c.get("venue") or c.get("address"))}
    s = SCENES[inv["kind"]]
    return s["first"] + [x for x in scene_order(inv) if not empty.get(x)] + s["last"]


def photo_url(inv: Dict[str, Any], key: str, owner: bool = False) -> str:
    if not key:
        return ""
    return "/dashboard/invitations/photos/%s.jpg" % key if owner else "/i/%s/p/%s.jpg" % (inv["slug"], key)


def _day_text(value: Optional[datetime], offset: int) -> str:
    """"14 February 2027, 18:00", in the owner's time."""
    local = _local(value, offset)
    return "%d %s %d, %s" % (local.day, local.strftime("%B"), local.year, local.strftime("%H:%M")) if local else ""


def photo_keys(content: Dict[str, Any]) -> List[str]:
    """Every photo an invitation's details use."""
    keys = [content.get("photo") or ""] + [s.get("photo") or "" for s in content.get("story") or []]
    keys += [s.get("photo") or "" for s in content.get("photos") or []]
    return [k for k in keys if k]


def host_of(inv: Dict[str, Any]) -> str:
    """Who invites: "Ayesha & Rahim", or the person whose birthday it is."""
    c = inv["content"]
    if inv["kind"] in COUPLE_KINDS:
        names = c.get("names") or ["", ""]
        return "%s & %s" % (names[0], names[1])
    return c.get("name") or ""


def view(inv: Dict[str, Any], edit_limit: int) -> Dict[str, Any]:
    """What the pages show for one invitation."""
    c = inv["content"]
    names = c.get("names") or [c.get("name") or "", ""]
    address = ", ".join(x for x in (c.get("venue"), c.get("address")) if x)
    return dict(inv, **urls(inv), state=state(inv), parts=when_parts(inv), kind_name=KINDS[inv["kind"]]["name"],
                kind_icon=KINDS[inv["kind"]].get("icon", "calendar"),
                edits_left=max(0, edit_limit - inv["edits"]), palette=palette_of(inv), names=names, host=host_of(inv),
                initials=[(n or "?")[:1].upper() for n in names],
                day=_local(inv["starts_at"], inv["utc_offset"]),
                closes_text=_day_text(inv["closes_at"], inv["utc_offset"]), ends_text=_day_text(inv["ends_at"], inv["utc_offset"]),
                map_url="https://www.google.com/maps/search/?api=1&query=" + quote(address) if address else "")


# ------------------------------------------------------------ validation

def _rows(value: Any, most: int, label: str, field: str, parts: List[tuple]) -> List[Dict[str, str]]:
    """A list of small rows, e.g. the programme. parts: (key, label, limit). Empty rows are dropped."""
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > most:
        raise ValidationError("%s can have up to %d lines." % (label, most), field)
    out = []
    for i, item in enumerate(value):
        item = item if isinstance(item, dict) else {}
        row = {key: check_text("%s_%d_%s" % (field, i, key), name, normalize_text(item.get(key)), limit, False)
               for key, name, limit in parts}
        if any(row.values()):
            out.append(row)
    return out


def _common(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    """The details every type has: the first line, the message, when, where and the closing words."""
    offset = body.get("utc_offset")
    if not isinstance(offset, int) or isinstance(offset, bool) or not -840 <= offset <= 840:
        raise ValidationError("The time zone is missing. Reload the page, then try again.", "starts")
    content = {
        "intro": check_text("intro", "The first line", normalize_text(body.get("intro")), INTRO_LIMIT, False),
        "message": validate_multiline("message", "The message", body.get("message"), MESSAGE_LIMIT),
        "venue": check_text("venue", "The venue", normalize_text(body.get("venue")), VENUE_LIMIT, False),
        "address": check_text("address", "The address", normalize_text(body.get("address")), ADDRESS_LIMIT, False),
        "closing": validate_multiline("closing", "The closing words", body.get("closing"), CLOSING_LIMIT),
    }
    starts = _parse_local("starts", "The date and time", body.get("starts"), offset, True)
    ends = _parse_local("ends", "The end", body.get("ends"), offset, False)
    closes = _parse_local("closes", "The reply date", body.get("closes"), offset, False)
    if not ends:            # the end of that day, in the owner's time
        local = _local(starts, offset)
        ends = local.replace(hour=23, minute=59, second=0, microsecond=0).astimezone(timezone.utc)
    if ends < starts:
        raise ValidationError("The end must be after the start.", "ends")
    if closes and closes > ends:
        raise ValidationError("Replies must close before the invitation ends.", "closes")
    if creating and starts < datetime.now(timezone.utc):
        raise ValidationError("The date is in the past.", "starts")
    return {"content": content, "starts_at": starts, "ends_at": ends, "closes_at": closes, "utc_offset": offset}


def _couple(body: Dict[str, Any], d: Dict[str, Any]) -> List[str]:
    names = body.get("names") if isinstance(body.get("names"), list) else []
    names = (names + ["", ""])[:2]
    names = [check_text("name_%d" % i, "The name", normalize_text(n), NAME_LIMIT, True) for i, n in enumerate(names)]
    d["title"] = "%s & %s" % (names[0], names[1])
    d["content"].update(names=names, photo=normalize_text(body.get("photo")))
    return names


def validate_wedding(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    d = _common(body, creating)
    _couple(body, d)
    story = _rows(body.get("story"), STORY_MAX, "Our story", "story",
                  [("date", "The date", STORY_DATE_LIMIT), ("text", "The line", STORY_TEXT_LIMIT), ("photo", "The photo", 16)])
    for i, item in enumerate(story):
        if item["photo"] and not item["text"] and not item["date"]:
            raise ValidationError("Add a date or a line to this photo.", "story_%d_text" % i)
    programme = _rows(body.get("programme"), PROGRAMME_MAX, "The programme", "programme",
                      [("time", "The time", PROGRAMME_TIME_LIMIT), ("title", "What happens", PROGRAMME_TITLE_LIMIT)])
    for i, item in enumerate(programme):
        if item["time"] and not item["title"]:
            raise ValidationError("Add what happens at %s." % item["time"], "programme_%d_title" % i)
    d["content"].update(story=story, programme=programme)
    return d


def validate_engagement(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    d = _common(body, creating)
    _couple(body, d)
    return d


def validate_birthday(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    d = _common(body, creating)
    name = check_text("name", "The name", normalize_text(body.get("name")), NAME_LIMIT, True)
    age = body.get("age")
    if age in (None, ""):
        age = None
    elif isinstance(age, str) and age.strip().isdigit():
        age = int(age.strip())
    if age is not None and (not isinstance(age, int) or isinstance(age, bool) or not 1 <= age <= AGE_MAX):
        raise ValidationError("The age must be a number from 1 to %d, or empty." % AGE_MAX, "age")
    photos = _rows(body.get("photos"), PRINTS_MAX, "The photos", "photos",
                   [("photo", "The photo", 16), ("text", "The caption", CAPTION_LIMIT)])
    photos = [p for p in photos if p["photo"]]          # a caption without a photo has nothing to show
    d["title"] = "%s's birthday" % name
    d["content"].update(name=name, age=age, photos=photos)
    return d


VALIDATORS = {"wedding": validate_wedding, "engagement": validate_engagement, "birthday": validate_birthday}


def _check_photos(user: Dict[str, Any], invitation_id: Optional[int], content: Dict[str, Any]) -> None:
    """Photo keys must be the owner's own uploads or photos already in this invitation."""
    keys = photo_keys(content)
    usable = repo.usable_photo_keys(db(), user["id"], invitation_id, [k for k in keys if KEY_RE.match(k)])
    if content.get("photo") and content["photo"] not in usable:
        raise ValidationError("The photo could not be found. Choose it again.", "photo")
    for rows in ("story", "photos"):
        for i, item in enumerate(content.get(rows) or []):
            if item.get("photo") and item["photo"] not in usable:
                raise ValidationError("This photo could not be found. Choose it again.", "%s_%d_text" % (rows, i))


def validate_reply(body: Dict[str, Any]) -> Dict[str, Any]:
    name = check_text("name", "Your name", normalize_text(body.get("name")), GUEST_NAME_LIMIT, True)
    coming = body.get("coming")
    if not isinstance(coming, bool):
        raise ValidationError("Tell us whether you are coming.", "coming")
    people = body.get("people", 1)
    if not coming:
        people = 0
    elif not isinstance(people, int) or isinstance(people, bool) or not 1 <= people <= PEOPLE_MAX:
        raise ValidationError("Choose how many people are coming, from 1 to %d." % PEOPLE_MAX, "people")
    message = validate_multiline("message", "The message", body.get("message"), GUEST_MESSAGE_LIMIT)
    if LINK_RE.search(name) or LINK_RE.search(message):
        raise ValidationError("Links can't be sent here.", "message")
    return {"name": name, "coming": coming, "people": people, "message": message}


# ------------------------------------------------------------ the owner

def _own(slug: str) -> Dict[str, Any]:
    inv = repo.get_own_invitation(db(), current_user()["id"], slug) if SLUG_RE.match(slug) else None
    if not inv:
        abort(404)
    return inv


@bp.get("/dashboard/invitations")
@login_required
def list_page():
    user = current_user()
    limit = user["plan_info"]["invitation_edits"]
    items = [view(i, limit) for i in repo.list_invitations(db(), user["id"])]
    return render_template("app/invitations.html", user=user, items=items, quota=quota(user), edit_limit=limit,
                           created=request.args.get("created", ""))


@bp.get("/dashboard/invitations/new")
@login_required
def choose_kind():
    user = current_user()
    if quota(user)["left"] == 0:
        return redirect("/dashboard/invitations?quota=1")
    return render_template("app/invitation_new.html", user=user, kinds=KINDS, quota=quota(user))


def _form(user: Dict[str, Any], kind: str, inv: Optional[Dict[str, Any]]):
    limit = user["plan_info"]["invitation_edits"]
    form, photos = None, {}
    if inv:
        form = dict(view(inv, limit), starts=_input_value(inv["starts_at"], inv["utc_offset"]),
                    ends=_input_value(inv["ends_at"], inv["utc_offset"]), closes=_input_value(inv["closes_at"], inv["utc_offset"]))
        for key in photo_keys(inv["content"]):
            photos[key] = photo_url(inv, key, owner=True)
    return render_template("app/invitation_edit.html", user=user, kind=kind, kind_name=KINDS[kind]["name"], inv=form,
                           photos=photos, quota=quota(user), edit_limit=limit, palettes=PALETTES[kind],
                           defaults=DEFAULT_TEXT[kind], story_max=STORY_MAX, programme_max=PROGRAMME_MAX,
                           prints_max=PRINTS_MAX, age_max=AGE_MAX, couple=kind in COUPLE_KINDS,
                           limits={"name": NAME_LIMIT, "intro": INTRO_LIMIT, "message": MESSAGE_LIMIT, "closing": CLOSING_LIMIT,
                                   "story_date": STORY_DATE_LIMIT, "story_text": STORY_TEXT_LIMIT, "venue": VENUE_LIMIT,
                                   "address": ADDRESS_LIMIT, "programme_time": PROGRAMME_TIME_LIMIT,
                                   "programme_title": PROGRAMME_TITLE_LIMIT, "caption": CAPTION_LIMIT})


@bp.get("/dashboard/invitations/new/<kind>")
@login_required
def new_invitation(kind: str):
    user = current_user()
    if kind not in KINDS or not KINDS[kind]["ready"]:
        abort(404)
    if quota(user)["left"] == 0:
        return redirect("/dashboard/invitations?quota=1")
    return _form(user, kind, None)


@bp.get("/dashboard/invitations/<slug>/edit")
@login_required
def edit_invitation(slug: str):
    inv = _own(slug)
    return _form(current_user(), inv["kind"], inv)


@bp.get("/dashboard/invitations/<slug>")
@login_required
def invitation_page(slug: str):
    user = current_user()
    inv = _own(slug)
    s = SCENES[inv["kind"]]
    return render_template("app/invitation.html", user=user, inv=view(inv, user["plan_info"]["invitation_edits"]),
                           replies=repo.invitation_replies(db(), inv["id"]), keep_days=KEEP_DAYS,
                           palettes=PALETTES[inv["kind"]], scene_names=s["names"], middle=s["middle"],
                           order=scene_order(inv), first=s["first"], last=s["last"])


@bp.get("/dashboard/invitations/<slug>/replies.xlsx")
@login_required
def replies_spreadsheet(slug: str):
    user = current_user()
    inv = _own(slug)
    if not user["plan_info"]["premium"]:
        return redirect("/account#plan")
    rows = ((r["name"], "Yes" if r["coming"] else "No", str(r["people"]), r["message"],
             r["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")) for r in repo.invitation_replies(db(), inv["id"]))
    data = xlsx("Replies", (("Name", 28), ("Coming", 10), ("People", 8), ("Message", 50), ("Replied (UTC)", 18)), rows)
    resp = Response(data, mimetype=MIME)
    resp.headers["Content-Disposition"] = 'attachment; filename="softcard-replies-%s.xlsx"' % slug
    return resp


@bp.get("/dashboard/invitations/photos/<key>.jpg")
@login_required
def own_photo(key: str):
    photo = repo.get_own_invitation_photo(db(), current_user()["id"], key) if KEY_RE.match(key) else None
    if photo is None:
        abort(404)
    resp = Response(photo, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable"       # a key never changes its photo
    return resp


def _body() -> Optional[Dict[str, Any]]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


@bp.post("/api/invitations/photos")
@api_login_required
def api_photo():
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    if limited("invite_photo", str(user["id"])):
        return api_error("Too many photos at once. Please try again later.", 429)
    try:
        photo = process_invite_photo(body.get("photo"))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    key = repo.add_invitation_photo(db(), user["id"], photo)
    if not key:
        return api_error("Too many photos are waiting to be saved. Save the invitation first, or try again tomorrow.", 429)
    return jsonify(key=key, url="/dashboard/invitations/photos/%s.jpg" % key), 201


def _palette(kind: str, value: Any) -> str:
    return value if value in PALETTES[kind] else next(iter(PALETTES[kind]))


@bp.post("/api/invitations")
@api_login_required
def api_create():
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    kind = body.get("kind")
    if kind not in VALIDATORS:
        return api_error("Choose the type of invitation.", 400, "kind")
    try:
        d = VALIDATORS[kind](body, True)
        _check_photos(user, None, d["content"])
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    d["kind"], d["palette"] = kind, _palette(kind, body.get("palette"))
    try:
        inv = repo.create_invitation(db(), user["id"], user["plan_info"]["invitation_quota"], d)
    except repo.QuotaReached:
        total = user["plan_info"]["invitation_quota"]
        return api_error("You have created the %s of the Basic plan. Upgrade to Premium to create more."
                         % ("invitation" if total == 1 else "%d invitations" % total), 403)
    current_app.logger.info("user %s created invitation %s", user["id"], inv["slug"])
    return jsonify(slug=inv["slug"], page=urls(inv)["page"], link=urls(inv)["link"]), 201


@bp.put("/api/invitations/<slug>")
@api_login_required
def api_update(slug: str):
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    inv = repo.get_own_invitation(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not inv:
        return api_error("This invitation does not exist.", 404)
    try:
        d = VALIDATORS[inv["kind"]](body, False)
        _check_photos(user, inv["id"], d["content"])
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    limit = user["plan_info"]["invitation_edits"]
    inv = repo.update_invitation(db(), user["id"], slug, limit, d)
    if inv is None:
        return api_error("This invitation does not exist.", 404)
    if inv == "limit":
        return api_error("This invitation has been changed %d times, which is the most. It can't be changed again." % limit, 403)
    return jsonify(slug=slug, page=urls(inv)["page"], edits_left=max(0, limit - inv["edits"]))


@bp.put("/api/invitations/<slug>/design")
@api_login_required
def api_design(slug: str):
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    inv = repo.get_own_invitation(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not inv:
        return api_error("This invitation does not exist.", 404)
    if body.get("palette") not in PALETTES[inv["kind"]]:
        return api_error("Choose one of the colour palettes.", 400, "palette")
    middle = SCENES[inv["kind"]]["middle"]
    scenes = body.get("scenes")
    if not isinstance(scenes, list) or len(set(scenes)) != len(scenes) or any(s not in middle for s in scenes):
        return api_error("Invalid request.", 400)
    inv = repo.set_invitation_design(db(), user["id"], slug, body["palette"], scenes)
    return jsonify(palette=inv["palette"], scenes=scene_order(inv))


def _flag(slug: str, flag: str):
    body = _body()
    on = body.get("on") if body else None
    if not isinstance(on, bool):
        return api_error("Invalid request.", 400)
    if not SLUG_RE.match(slug) or not repo.set_invitation_flag(db(), current_user()["id"], slug, flag, on):
        return api_error("This invitation does not exist.", 404)
    return jsonify(on=on)


@bp.put("/api/invitations/<slug>/notify")
@api_login_required
def api_notify(slug: str):
    return _flag(slug, "notify")


@bp.put("/api/invitations/<slug>/replies")
@api_login_required
def api_replies_on(slug: str):
    return _flag(slug, "replies_on")


@bp.delete("/api/invitations/<slug>")
@api_login_required
def api_delete(slug: str):
    user = current_user()
    if not SLUG_RE.match(slug) or not repo.delete_invitation(db(), user["id"], slug):
        return api_error("This invitation does not exist.", 404)
    current_app.logger.info("user %s deleted invitation %s", user["id"], slug)
    return jsonify(deleted=True)


@bp.delete("/api/invitations/<slug>/replies/<int:reply_id>")
@api_login_required
def api_delete_reply(slug: str, reply_id: int):
    if not SLUG_RE.match(slug) or not repo.delete_invitation_reply(db(), current_user()["id"], slug, reply_id):
        return api_error("This reply does not exist.", 404)
    return jsonify(deleted=True)


# ---------------------------------------------------------------- public

def _private(resp: Response) -> Response:
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "private, no-cache"
    resp.headers["Referrer-Policy"] = "no-referrer"         # the link is private: don't send it to other sites
    return resp


@bp.get("/i/<slug>")
def public_invitation(slug: str):
    inv = repo.get_public_invitation(db(), slug) if SLUG_RE.match(slug) else None
    if not inv:
        abort(404)
    v = view(inv, 0)
    if v["state"] == "ended":
        resp = Response(render_template("invite_ended.html", inv=v))
    else:
        c = inv["content"]
        photo = photo_url(inv, c.get("photo") or "")
        story = [dict(s, url=photo_url(inv, s.get("photo") or "")) for s in c.get("story") or []]
        prints = [dict(s, url=photo_url(inv, s.get("photo") or "")) for s in c.get("photos") or []]
        cover = photo or (prints[0]["url"] if prints else "")
        template = "invite_birthday.html" if inv["kind"] == "birthday" else "invite_wedding.html"
        resp = Response(render_template(template, inv=v, c=c, photo=photo, story=story, prints=prints, scenes=scenes_shown(inv),
                                        defaults=DEFAULT_TEXT[inv["kind"]], branding=not inv["premium"],
                                        people_max=PEOPLE_MAX, preview=request.args.get("preview") == "1",
                                        og_image=base_url() + (cover or "/assets/images/invite/" + PREVIEW_IMAGES[inv["kind"]]),
                                        token=_signer().dumps(slug) if v["state"] == "open" else ""))
    resp.headers["Content-Security-Policy"] = CSP_INVITE
    return _private(resp)


@bp.get("/i/<slug>/p/<key>.jpg")
def public_photo(slug: str, key: str):
    row = repo.get_public_invitation_photo(db(), slug, key) if SLUG_RE.match(slug) and KEY_RE.match(key) else None
    if not row or row["ends_at"] <= datetime.now(timezone.utc):
        abort(404)
    resp = _private(Response(bytes(row["photo"]), mimetype="image/jpeg"))
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp


def _check_token(slug: str, token: Any) -> Optional[tuple]:
    """None if the form token is good, otherwise (message, status)."""
    try:
        signed, since = _signer().loads(token if isinstance(token, str) else "", max_age=FORM_MAX_SECONDS, return_timestamp=True)
        if signed != slug:
            raise BadSignature("another invitation")
    except SignatureExpired:
        return "This page has been open for a long time. Reload it, then try again.", 400
    except BadSignature:
        return "Please reload the page, then try again.", 400
    if (datetime.now(timezone.utc) - since).total_seconds() < FORM_MIN_SECONDS:
        return "Please wait a moment, then send it again.", 429
    return None


@bp.post("/api/i/<slug>/reply")
def api_reply(slug: str):
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    inv = repo.get_public_invitation(db(), slug) if SLUG_RE.match(slug) else None
    if not inv:
        return api_error("This invitation does not exist.", 404)
    if body.get("company_site"):                       # people can't see this field
        return jsonify(replied=True)
    if state(inv) != "open":
        return api_error("Replies to this invitation have closed.", 409)
    try:
        reply = validate_reply(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    problem = _check_token(slug, body.get("token"))
    if problem:
        return api_error(*problem)
    if limited("event_visitor", client_ip()) or limited("invite_reply", str(inv["id"])):
        return api_error("Too many replies at once. Please try again later.", 429)
    result = repo.add_invitation_reply(db(), inv["id"], reply, REPLIES_KEPT_MAX)
    if result == "gone":
        return api_error("This invitation does not exist.", 404)
    if result == "kept_max":
        return api_error("This invitation can't take more replies.", 409)
    current_app.logger.info("invitation %s: somebody replied", slug)
    if inv["notify"] and not limited("event_email", str(inv["user_id"])):
        owner = repo.get_user(db(), inv["user_id"])
        if owner:
            send_email(owner["email"], "invitation_reply", name=reply["name"], coming=reply["coming"], people=reply["people"],
                       title=inv["title"], total=inv["coming"] + reply["people"], page_url=base_url() + urls(inv)["page"])
    return jsonify(replied=True, coming=reply["coming"])


# ------------------------------------------------------------ background

def forget_old() -> int:
    removed = repo.forget_old_invitations(db(), KEEP_DAYS)
    if removed:
        current_app.logger.info("deleted %d replies of past invitations", removed)
    return removed


def start(app: Flask) -> None:
    """Delete old replies and photos every hour."""
    def loop() -> None:
        while not stop.wait(CLEANUP_EVERY):
            try:
                with app.app_context():
                    forget_old()
            except Exception:
                app.logger.exception("could not delete the replies of past invitations")

    stop = threading.Event()
    threading.Thread(target=loop, name="invitation-replies", daemon=True).start()
