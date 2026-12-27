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
                                                              {names, photo}, birthday {name, age, photos},
                                                              house_party {host, wording, title, whatson, bring, dress,
                                                              parking, kids, pets, hide_address}, business {occasion,
                                                              wording, company, title, logo, host, host_title, photos,
                                                              facts, programme, whatson, parking, entrance, bring,
                                                              contact_name, contact_phone, ask_diet, ask_vehicle}
  PUT    /api/invitations/<slug>                      change the details (same fields, without kind)
  PUT    /api/invitations/<slug>/design               {palette, scenes}; not counted as a change (Business:
                                                              palette is the company colour, #rrggbb)
  PUT    /api/invitations/<slug>/notify               email the owner about replies? {on}
  PUT    /api/invitations/<slug>/replies              can guests reply? {on}
  DELETE /api/invitations/<slug>                      delete the invitation, its photos and replies
  DELETE /api/invitations/<slug>/replies/<id>         remove one reply
  GET    /i/<slug>                                    the invitation (what the link and QR code open); never in search engines
  GET    /i/<slug>/p/<key>.jpg                        one of its photos (a Business logo is a PNG)
  GET    /i/<slug>/theme.css                          Business: the colours made from the company colour
  POST   /api/i/<slug>/reply                          reply {name, coming, people, message, token}; Business also
                                                      {company, job_title, diet, vehicle}. A house party that hides
                                                      its address gives it to guests who are coming.

Plans: on Basic a new invitation costs a credit (usage.py); deleting one doesn't give it back. Premium has no
limit. Every invitation's details can be changed invitation_edits times. The design (palette, the order of the scenes
in the middle, hidden scenes) can be changed any time.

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

from . import repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .contacts import LINK_RE
from .events import _input_value, _local, _offset_label, _parse_local, base_url
from .mailer import send_email
from .photo import process_invite_photo, process_logo
from .spreadsheet import MIME, xlsx
from .validation import ValidationError, check_text, normalize_text, validate_multiline

bp = Blueprint("invitations", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
KEY_RE = re.compile(r"^[0-9a-f]{16}$")
NAME_LIMIT, INTRO_LIMIT, MESSAGE_LIMIT, CLOSING_LIMIT = 60, 120, 500, 300
STORY_MAX, STORY_DATE_LIMIT, STORY_TEXT_LIMIT = 6, 40, 160
PRINTS_MAX, CAPTION_LIMIT = 6, 80     # birthday and business photos
AGE_MAX = 130
HOST_LIMIT, TITLE_LIMIT, EXTRA_LIMIT, COMPANY_LIMIT, CONTACT_LIMIT, PHONE_LIMIT = 80, 100, 160, 80, 80, 30
WHATSON_MAX, WHATSON_TEXT_LIMIT = 6, 80
WHATSON_ICONS = {"food": "Food", "drinks": "Drinks", "music": "Music", "games": "Games", "dance": "Dancing", "gift": "Gifts",
                 "talk": "Talks", "other": "Other"}
FACTS_MAX, FACT_LABEL_LIMIT, FACT_SUFFIX_LIMIT, FACT_VALUE_MAX = 3, 40, 4, 10 ** 9
WHO_LIMIT = 60
REPLY_COMPANY_LIMIT, REPLY_DIET_LIMIT, REPLY_VEHICLE_LIMIT = 80, 120, 20
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
BRAND_DEFAULT = "#1d4ed8"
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
    "house_party": {"name": "House party", "ready": True, "icon": "users",
                    "about": "A warm evening at home, or a housewarming."},
    "business": {"name": "Business", "ready": True, "icon": "briefcase",
                 "about": "An opening, a visit or a get-together, in your company's colour."},
}
COUPLE_KINDS = ("wedding", "engagement")
OCCASIONS = {"opening": "Opening", "visit": "Visit", "together": "Get-together"}
OCCASION_ABOUT = {"opening": "For example a new shop or office opening", "visit": "For example \u201cCoffee at our office\u201d or a factory visit",
                  "together": "For example an end-of-year dinner or a customer evening"}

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
    "house_party": {
        "first": ["cover", "door"],
        "middle": ["room", "whatson", "when"],
        "last": ["reply"],
        "names": {"cover": "The house", "door": "The door", "room": "The room", "whatson": "What's on",
                  "when": "When and where", "reply": "Reply"},
    },
}
# Business: the scenes depend on the occasion (scene_key).
_BUSINESS_NAMES = {"logo": "Logo", "invite": "You are invited", "building": "The building", "about": "Who we are",
                   "tour": "The tour", "whatson": "What's on", "programme": "Programme", "when": "Date and place",
                   "reply": "Reply"}
for _occasion, _middle in (("opening", ["invite", "building", "about", "programme", "when"]),
                           ("visit", ["invite", "tour", "programme", "when"]),
                           ("together", ["invite", "whatson", "programme", "when"])):
    SCENES["business:" + _occasion] = {"first": ["logo"], "middle": _middle, "last": ["reply"], "names": _BUSINESS_NAMES}
PALETTES = {
    "wedding": {"blush": "Blush", "sage": "Sage", "midnight": "Midnight"},
    "engagement": {"rosegold": "Rose gold", "champagne": "Champagne", "emerald": "Emerald"},
    "birthday": {"confetti": "Confetti", "pastel": "Pastel", "party": "Party night"},
    "house_party": {"dusk": "Dusk", "cosy": "Cosy", "garden": "Garden"},
    "business": {},             # the company colour instead
}
DEFAULT_TEXT = {
    "wedding": {"intro": "Together with their families", "closing": "Thank you. We can't wait to celebrate with you.",
                "message": "We would love you to be with us."},
    "engagement": {"intro": "Save the date", "closing": "Thank you. We can't wait to celebrate with you.",
                   "message": "We're engaged, and we would love to celebrate with you."},
    "birthday": {"intro": "You're invited to", "closing": "Thank you! See you at the party.",
                 "message": "Come and celebrate with me."},
    "house_party": {"intro": "You're invited to", "closing": "See you there!",
                    "message": "Come over for good food, music and good company.",
                    "title_party": "A house party", "title_home": "Our new home"},
    "business": {"intro": "", "closing": "", "message": ""},
}
# Business wording: Formal or Friendly.
BUSINESS_WORDS = {
    "formal": {"invited": "You are cordially invited", "question": "Will you attend?", "reply": "Kindly reply",
               "closing": "We look forward to welcoming you.", "why": "Why we are inviting you"},
    "friendly": {"invited": "You're invited", "question": "Can you make it?", "reply": "Let us know",
                 "closing": "See you there!", "why": "Why we'd love you to come"},
}
PREVIEW_IMAGES = {"wedding": "wedding-preview.jpg", "engagement": "engagement-preview.jpg", "birthday": "birthday-preview.jpg",
                  "house_party": "house-party-preview.jpg", "business": "business-preview.jpg"}
TEMPLATES = {"birthday": "invite_birthday.html", "house_party": "invite_house.html", "business": "invite_business.html"}


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="invitation-reply")


# ------------------------------------------------------------- the state

def state(inv: Dict[str, Any], now: Optional[datetime] = None) -> str:
    """open (guests can reply), closed (replies have closed or are switched off) or ended (the page shows nothing)."""
    now = now or datetime.now(timezone.utc)
    if inv["ends_at"] <= now or (inv.get("live_until") and inv["live_until"] <= now):
        return "ended"
    if not inv["replies_on"] or (inv["closes_at"] or inv["starts_at"]) <= now:
        return "closed"
    return "open"


def quota(user: Dict[str, Any]) -> Dict[str, Any]:
    """The account's credits and whether it can create an invitation (usage.for_new)."""
    return usage.for_new(user, "invitation")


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
    """The palette's key, or for Business the company colour."""
    return _palette(inv["kind"], inv["palette"])


def scene_key(inv: Dict[str, Any]) -> str:
    """Which SCENES entry: the kind, or for Business the kind and occasion."""
    if inv["kind"] == "business":
        occasion = (inv.get("content") or {}).get("occasion")
        return "business:" + (occasion if occasion in OCCASIONS else "opening")
    return inv["kind"]


def scene_order(inv: Dict[str, Any]) -> List[str]:
    """The middle scenes the owner shows, in their order."""
    middle = SCENES[scene_key(inv)]["middle"]
    chosen = inv["scenes"] if isinstance(inv["scenes"], list) else middle
    return [s for s in chosen if s in middle]


def scenes_shown(inv: Dict[str, Any]) -> List[str]:
    """Every scene of the page, in order, without those that have nothing to show."""
    c = inv["content"]
    empty = {"story": not c.get("story"), "programme": not c.get("programme"), "photos": not c.get("photos"),
             "place": not (c.get("venue") or c.get("address")), "whatson": not c.get("whatson"),
             "tour": not c.get("photos"), "about": not (c.get("photos") or c.get("facts"))}
    s = SCENES[scene_key(inv)]
    return s["first"] + [x for x in scene_order(inv) if not empty.get(x)] + s["last"]


def photo_url(inv: Dict[str, Any], key: str, owner: bool = False) -> str:
    if not key:
        return ""
    return "/dashboard/invitations/photos/%s.jpg" % key if owner else "/i/%s/p/%s.jpg" % (inv["slug"], key)


def _day_text(value: Optional[datetime], offset: int) -> str:
    """"14 February 2027, 18:00", in the owner's time."""
    local = _local(value, offset)
    return "%d %s %d, %s" % (local.day, local.strftime("%B"), local.year, local.strftime("%H:%M")) if local else ""


def _check_live(body: Dict[str, Any], d: Dict[str, Any], until: Optional[datetime]) -> None:
    """A Basic invitation's date must fall while it is live (usage.check_live). Without an end
    of its own, the end of the day is shortened to the time it stops being live."""
    own_end = bool(normalize_text(body.get("ends")))
    if until is not None and not own_end and d["starts_at"] <= until < d["ends_at"]:
        d["ends_at"] = until
    usage.check_live(d["starts_at"], d["ends_at"] if own_end else None, until, "invitation", d["utc_offset"])


def photo_keys(content: Dict[str, Any]) -> List[str]:
    """Every photo an invitation's details use."""
    keys = [content.get("photo") or ""] + [s.get("photo") or "" for s in content.get("story") or []]
    keys += [s.get("photo") or "" for s in content.get("photos") or []] + [content.get("logo") or ""]
    return [k for k in keys if k]


def host_of(inv: Dict[str, Any]) -> str:
    """Who invites: "Bride Name & Groom Name", or the person whose birthday it is."""
    c = inv["content"]
    if inv["kind"] in COUPLE_KINDS:
        names = c.get("names") or ["", ""]
        return "%s & %s" % (names[0], names[1])
    if inv["kind"] == "house_party":
        return c.get("host") or ""
    if inv["kind"] == "business":
        return c.get("company") or ""
    return c.get("name") or ""


def party_title(c: Dict[str, Any]) -> str:
    """A house party's title, or the default for its wording."""
    d = DEFAULT_TEXT["house_party"]
    return c.get("title") or (d["title_home"] if c.get("wording") == "home" else d["title_party"])


def words(inv: Dict[str, Any]) -> Dict[str, str]:
    """Business: the texts of its wording (Formal or Friendly)."""
    c = inv.get("content") or {}
    return BUSINESS_WORDS["friendly" if c.get("wording") == "friendly" else "formal"]


def view(inv: Dict[str, Any], edit_limit: int) -> Dict[str, Any]:
    """What the pages show for one invitation."""
    c = inv["content"]
    names = c.get("names") or [c.get("name") or "", ""]
    address = ", ".join(x for x in (c.get("venue"), c.get("address")) if x)
    return dict(inv, **urls(inv), state=state(inv), parts=when_parts(inv), kind_name=KINDS[inv["kind"]]["name"],
                kind_icon=KINDS[inv["kind"]].get("icon", "calendar"),
                edits_left=max(0, edit_limit - inv["edits"]), palette=palette_of(inv), names=names, host=host_of(inv),
                live_text=usage.until_text(inv.get("live_until"), inv["utc_offset"]),
                initials=[(n or "?")[:1].upper() for n in names],
                day=_local(inv["starts_at"], inv["utc_offset"]),
                closes_text=_day_text(inv["closes_at"], inv["utc_offset"]), ends_text=_day_text(inv["ends_at"], inv["utc_offset"]),
                occasion=c.get("occasion", ""), occasion_name=OCCASIONS.get(c.get("occasion", ""), ""),
                map_url="https://www.google.com/maps/search/?api=1&query=" + quote(address) if address else "")


def _clock(inv: Dict[str, Any]) -> str:
    """House party: the angles of the wall clock's hands at the party time, for invite.js (data-vars)."""
    start = _local(inv["starts_at"], inv["utc_offset"])
    return '{"--ha": "%sdeg", "--ma": "%ddeg"}' % (round((start.hour % 12) * 30 + start.minute * 0.5, 1), start.minute * 6)


# --------------------------------------------------------- company colour

def _rgb(value: str) -> tuple:
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb: tuple) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(x))) for x in rgb)


def _mix(a: tuple, b: tuple, t: float) -> tuple:
    """t of b into a."""
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _luminance(rgb: tuple) -> float:
    def lin(x: float) -> float:
        x /= 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple, b: tuple) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def brand_colours(brand: str) -> Dict[str, str]:
    """The page's colours from the company colour; text and buttons always stay readable (WCAG contrast)."""
    white, black, ink = (255, 255, 255), (0, 0, 0), (29, 35, 48)
    b = _rgb(brand if HEX_RE.match(brand or "") else BRAND_DEFAULT)
    bg = _mix(white, b, 0.05)
    accent = b                       # headings and lines: darkened until readable on the page
    for _ in range(12):
        if contrast(accent, bg) >= 4.5:
            break
        accent = _mix(accent, black, 0.12)
    button_ink = white if contrast(white, b) >= contrast(ink, b) else ink
    button = b
    if contrast(button_ink, button) < 4.5:            # a mid colour: darken the button a little
        for _ in range(12):
            button = _mix(button, black if button_ink == white else white, 0.1)
            if contrast(button_ink, button) >= 4.5:
                break
    return {"--bg": _hex(bg), "--bg2": _hex(_mix(white, b, 0.13)), "--card": "#ffffff", "--ink": _hex(ink),
            "--soft": "#545c6b", "--line": _hex(_mix(white, b, 0.22)), "--accent": _hex(accent), "--brand": _hex(b),
            "--btn": _hex(button), "--btn-ink": _hex(button_ink), "--evening": _hex(_mix(black, b, 0.32)),
            "--evening2": _hex(_mix(black, b, 0.75)), "--shadow": "rgba(15, 23, 42, .14)"}


def _theme_url(inv: Dict[str, Any]) -> str:
    if inv["kind"] != "business":
        return ""
    return "/i/%s/theme.css?c=%s" % (inv["slug"], palette_of(inv)[1:])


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


def _text(body: Dict[str, Any], key: str, label: str, limit: int, required: bool = False) -> str:
    return check_text(key, label, normalize_text(body.get(key)), limit, required)


def _yes(body: Dict[str, Any], key: str) -> bool:
    return body.get(key) is True


def _whatson(body: Dict[str, Any]) -> List[Dict[str, str]]:
    rows = _rows(body.get("whatson"), WHATSON_MAX, "What's on", "whatson",
                 [("icon", "The picture", 12), ("text", "The line", WHATSON_TEXT_LIMIT)])
    for row in rows:
        if row["icon"] not in WHATSON_ICONS:
            row["icon"] = "other"
    return [r for r in rows if r["text"]]


def validate_house_party(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    d = _common(body, creating)
    host = _text(body, "host", "Who invites", HOST_LIMIT, True)
    c = {"host": host, "wording": "home" if body.get("wording") == "home" else "party",
         "title": _text(body, "title", "The title", TITLE_LIMIT), "whatson": _whatson(body),
         "bring": _text(body, "bring", "What to bring", EXTRA_LIMIT), "dress": _text(body, "dress", "The dress code", EXTRA_LIMIT),
         "parking": _text(body, "parking", "Parking", EXTRA_LIMIT), "kids": _yes(body, "kids"), "pets": _yes(body, "pets"),
         "hide_address": _yes(body, "hide_address")}
    d["content"].update(c)
    d["title"] = "%s \u00b7 %s" % (party_title(c), host)
    return d


def _facts(body: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = _rows(body.get("facts"), FACTS_MAX, "The key facts", "facts",
                 [("value", "The number", 13), ("suffix", "After the number", FACT_SUFFIX_LIMIT), ("label", "What it counts", FACT_LABEL_LIMIT)])
    out = []
    for i, row in enumerate(rows):
        value = row["value"].replace(",", "").replace(" ", "")
        if not value.isdigit() or int(value) > FACT_VALUE_MAX:
            raise ValidationError("Write a whole number, for example 25.", "facts_%d_value" % i)
        if not row["label"]:
            raise ValidationError("Add what the number counts, for example \u201cyears in business\u201d.", "facts_%d_label" % i)
        out.append({"value": int(value), "suffix": row["suffix"], "label": row["label"]})
    return out


def validate_business(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    d = _common(body, creating)
    occasion = body.get("occasion")
    if occasion not in OCCASIONS:
        raise ValidationError("Choose the occasion.", "occasion")
    programme = _rows(body.get("programme"), PROGRAMME_MAX, "The programme", "programme",
                      [("time", "The time", PROGRAMME_TIME_LIMIT), ("title", "What happens", PROGRAMME_TITLE_LIMIT),
                       ("who", "Who", WHO_LIMIT)])
    for i, item in enumerate(programme):
        if not item["title"]:
            raise ValidationError("Add what happens%s." % (" at " + item["time"] if item["time"] else ""), "programme_%d_title" % i)
    photos = _rows(body.get("photos"), PRINTS_MAX, "The photos", "photos",
                   [("photo", "The photo", 16), ("text", "The caption", CAPTION_LIMIT)])
    c = {"occasion": occasion, "wording": "friendly" if body.get("wording") == "friendly" else "formal",
         "company": _text(body, "company", "The company", COMPANY_LIMIT, True),
         "title": _text(body, "title", "What it is", TITLE_LIMIT, True),
         "logo": normalize_text(body.get("logo")),
         "host": _text(body, "host", "The host", HOST_LIMIT), "host_title": _text(body, "host_title", "The host's job title", HOST_LIMIT),
         "photos": [p for p in photos if p["photo"]], "facts": _facts(body), "programme": programme, "whatson": _whatson(body),
         "parking": _text(body, "parking", "Parking", EXTRA_LIMIT), "entrance": _text(body, "entrance", "The entrance", EXTRA_LIMIT),
         "bring": _text(body, "bring", "What to bring", EXTRA_LIMIT),
         "contact_name": _text(body, "contact_name", "The contact person", CONTACT_LIMIT),
         "contact_phone": _text(body, "contact_phone", "The phone number", PHONE_LIMIT),
         "ask_diet": _yes(body, "ask_diet"), "ask_vehicle": _yes(body, "ask_vehicle")}
    d["content"].update(c)
    d["title"] = "%s \u00b7 %s" % (c["title"], c["company"])
    return d


VALIDATORS = {"wedding": validate_wedding, "engagement": validate_engagement, "birthday": validate_birthday,
              "house_party": validate_house_party, "business": validate_business}


def _check_photos(user: Dict[str, Any], invitation_id: Optional[int], content: Dict[str, Any]) -> None:
    """Photo keys must be the owner's own uploads or photos already in this invitation."""
    keys = photo_keys(content)
    usable = repo.usable_photo_keys(db(), user["id"], invitation_id, [k for k in keys if KEY_RE.match(k)])
    if content.get("photo") and content["photo"] not in usable:
        raise ValidationError("The photo could not be found. Choose it again.", "photo")
    if content.get("logo") and content["logo"] not in usable:
        raise ValidationError("The logo could not be found. Choose it again.", "logo")
    for rows in ("story", "photos"):
        for i, item in enumerate(content.get(rows) or []):
            if item.get("photo") and item["photo"] not in usable:
                raise ValidationError("This photo could not be found. Choose it again.", "%s_%d_text" % (rows, i))


def validate_reply(body: Dict[str, Any], inv: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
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
    out = {"name": name, "coming": coming, "people": people, "message": message}
    if inv and inv["kind"] == "business":
        c = inv["content"]
        out["company"] = _text(body, "company", "Your company", REPLY_COMPANY_LIMIT)
        out["job_title"] = _text(body, "job_title", "Your job title", REPLY_COMPANY_LIMIT)
        out["diet"] = _text(body, "diet", "Dietary needs", REPLY_DIET_LIMIT) if c.get("ask_diet") and coming else ""
        out["vehicle"] = _text(body, "vehicle", "The vehicle number", REPLY_VEHICLE_LIMIT) if c.get("ask_vehicle") and coming else ""
        if any(LINK_RE.search(out[k]) for k in ("company", "job_title", "diet", "vehicle")):
            raise ValidationError("Links can't be sent here.", "company")
    return out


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
    if not quota(user)["enough"]:
        return redirect("/dashboard/invitations?quota=1")
    return render_template("app/invitation_new.html", user=user, kinds=KINDS, quota=quota(user))


def _form(user: Dict[str, Any], kind: str, inv: Optional[Dict[str, Any]], occasion: str = ""):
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
                           whatson_max=WHATSON_MAX, whatson_icons=WHATSON_ICONS, facts_max=FACTS_MAX, occasions=OCCASIONS,
                           occasion_about=OCCASION_ABOUT, occasion=(inv["content"].get("occasion") if inv else occasion) or "opening",
                           brand=_palette("business", inv["palette"]) if inv else BRAND_DEFAULT,
                           limits={"name": NAME_LIMIT, "intro": INTRO_LIMIT, "message": MESSAGE_LIMIT, "closing": CLOSING_LIMIT,
                                   "story_date": STORY_DATE_LIMIT, "story_text": STORY_TEXT_LIMIT, "venue": VENUE_LIMIT,
                                   "address": ADDRESS_LIMIT, "programme_time": PROGRAMME_TIME_LIMIT,
                                   "programme_title": PROGRAMME_TITLE_LIMIT, "caption": CAPTION_LIMIT, "host": HOST_LIMIT,
                                   "title": TITLE_LIMIT, "extra": EXTRA_LIMIT, "company": COMPANY_LIMIT, "contact": CONTACT_LIMIT,
                                   "phone": PHONE_LIMIT, "whatson": WHATSON_TEXT_LIMIT, "fact_label": FACT_LABEL_LIMIT,
                                   "fact_suffix": FACT_SUFFIX_LIMIT, "who": WHO_LIMIT})


@bp.get("/dashboard/invitations/new/<kind>")
@login_required
def new_invitation(kind: str):
    user = current_user()
    if kind not in KINDS or not KINDS[kind]["ready"]:
        abort(404)
    if not quota(user)["enough"]:
        return redirect("/dashboard/invitations?quota=1")
    occasion = request.args.get("occasion", "")
    return _form(user, kind, None, occasion if occasion in OCCASIONS else "opening")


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
    s = SCENES[scene_key(inv)]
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
    business = inv["kind"] == "business"
    rows = ((r["name"],) + ((r["company"], r["job_title"]) if business else ())
            + ("Yes" if r["coming"] else "No", str(r["people"]), r["message"])
            + ((r["diet"], r["vehicle"]) if business else ())
            + (r["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M"),) for r in repo.invitation_replies(db(), inv["id"]))
    columns = ((("Name", 28),) + ((("Company", 26), ("Job title", 22)) if business else ())
               + (("Coming", 10), ("People", 8), ("Message", 50))
               + ((("Dietary needs", 26), ("Vehicle", 14)) if business else ()) + (("Replied (UTC)", 18),))
    data = xlsx("Replies", columns, rows)
    resp = Response(data, mimetype=MIME)
    resp.headers["Content-Disposition"] = 'attachment; filename="softcard-replies-%s.xlsx"' % slug
    return resp


@bp.get("/dashboard/invitations/photos/<key>.jpg")
@login_required
def own_photo(key: str):
    photo = repo.get_own_invitation_photo(db(), current_user()["id"], key) if KEY_RE.match(key) else None
    if photo is None:
        abort(404)
    resp = Response(photo, mimetype=_mime(photo))
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable"       # a key never changes its photo
    return resp


def _mime(data: bytes) -> str:
    """Photos are JPEGs; a Business logo is a PNG (to keep its transparency)."""
    return "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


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
        if body.get("kind") == "logo":
            photo = process_logo(body.get("photo"), "photo", 600, 250_000, "The logo")
        else:
            photo = process_invite_photo(body.get("photo"))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    key = repo.add_invitation_photo(db(), user["id"], photo)
    if not key:
        return api_error("Too many photos are waiting to be saved. Save the invitation first, or try again tomorrow.", 429)
    return jsonify(key=key, url="/dashboard/invitations/photos/%s.jpg" % key), 201


def _palette(kind: str, value: Any) -> str:
    if kind == "business":
        return value.lower() if isinstance(value, str) and HEX_RE.match(value) else BRAND_DEFAULT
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
        d["live_until"] = usage.live_until(user, "invitation")
        _check_live(body, d, d["live_until"])
        _check_photos(user, None, d["content"])
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    d["kind"], d["palette"] = kind, _palette(kind, body.get("palette"))
    try:
        inv = repo.create_invitation(db(), user["id"], usage.cost(user, "invitation"), usage.free_credits(), d)
    except repo.QuotaReached:
        return api_error("You have no credits left for a new invitation. Upgrade to Premium to create as many as you like.", 403)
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
    if inv["kind"] == "business":
        body["occasion"] = inv["content"].get("occasion")         # the occasion stays: the scenes depend on it
    try:
        d = VALIDATORS[inv["kind"]](body, False)
        _check_live(body, d, inv["live_until"])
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
    if inv["kind"] == "business":
        if not isinstance(body.get("palette"), str) or not HEX_RE.match(body["palette"]):
            return api_error("Choose the company colour.", 400, "palette")
        body["palette"] = body["palette"].lower()
    elif body.get("palette") not in PALETTES[inv["kind"]]:
        return api_error("Choose one of the colour palettes.", 400, "palette")
    middle = SCENES[scene_key(inv)]["middle"]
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
        template = TEMPLATES.get(inv["kind"], "invite_wedding.html")
        resp = Response(render_template(template, inv=v, c=c, photo=photo, story=story, prints=prints, scenes=scenes_shown(inv),
                                        logo=photo_url(inv, c.get("logo") or ""), words=words(inv), icons=WHATSON_ICONS,
                                        party_title=party_title(c) if inv["kind"] == "house_party" else "",
                                        clock=_clock(inv), theme=_theme_url(inv),
                                        defaults=DEFAULT_TEXT[inv["kind"]],
                                        people_max=PEOPLE_MAX, preview=request.args.get("preview") == "1",
                                        og_image=base_url() + (cover or "/assets/images/invite/" + PREVIEW_IMAGES[inv["kind"]]),
                                        token=_signer().dumps(slug) if v["state"] == "open" else ""))
    resp.headers["Content-Security-Policy"] = CSP_INVITE
    return _private(resp)


@bp.get("/i/<slug>/theme.css")
def theme_css(slug: str):
    """Business: the colours of the page, made from the company colour (a file, because the page allows no inline styles)."""
    inv = repo.get_public_invitation(db(), slug) if SLUG_RE.match(slug) else None
    if not inv or inv["kind"] != "business":
        abort(404)
    css = ".iv-palette-brand {\n%s\n}\n" % "\n".join("  %s: %s;" % kv for kv in brand_colours(palette_of(inv)).items())
    resp = _private(Response(css, mimetype="text/css"))
    resp.headers["Cache-Control"] = "private, max-age=86400"     # the URL changes with the colour
    return resp


@bp.get("/i/<slug>/p/<key>.jpg")
def public_photo(slug: str, key: str):
    row = repo.get_public_invitation_photo(db(), slug, key) if SLUG_RE.match(slug) and KEY_RE.match(key) else None
    if not row or row["ends_at"] <= datetime.now(timezone.utc):
        abort(404)
    resp = _private(Response(bytes(row["photo"]), mimetype=_mime(bytes(row["photo"]))))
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
        reply = validate_reply(body, inv)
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
    if inv["notify"] and usage.email_on("invitation_reply") and not limited("event_email", str(inv["user_id"])):
        owner = repo.get_user(db(), inv["user_id"])
        if owner:
            send_email(owner["email"], "invitation_reply", name=reply["name"], coming=reply["coming"], people=reply["people"],
                       title=inv["title"], total=inv["coming"] + reply["people"], page_url=base_url() + urls(inv)["page"])
    out = {"replied": True, "coming": reply["coming"]}
    c = inv["content"]
    if inv["kind"] == "house_party" and c.get("hide_address") and reply["coming"]:      # a private home: only for guests
        v = view(inv, 0)
        out.update(address=", ".join(x for x in (c.get("venue"), c.get("address")) if x), map_url=v["map_url"])
    return jsonify(out)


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
