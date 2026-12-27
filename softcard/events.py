"""Events: the owner creates an event and shares its private link; guests join without an account.

  GET    /dashboard/events                    the owner's events, and how many of the plan's events are used
  GET    /dashboard/events/new                form for a new event
  GET    /dashboard/events/<slug>             one event: link, QR code and the guests
  GET    /dashboard/events/<slug>/edit        form to change it (EDIT_LIMIT times)
  GET    /dashboard/events/<slug>/guests.xlsx the guests as a spreadsheet (Premium)
  POST   /api/events                          create  {title, host, starts, ends, closes, utc_offset, kind, venue, place,
                                                       online_url, description, price, agenda, info, questions,
                                                       phone_required, contact, profile, max_people, cover, notify}
  PUT    /api/events/<slug>                   change the details (same fields; remove_cover)
  PUT    /api/events/<slug>/notify            email the owner when somebody joins? {on}
  PUT    /api/events/<slug>/design            Premium: {accent, layout, logo | remove_logo}; not counted as a change
  DELETE /api/events/<slug>                   delete the event and its guests
  DELETE /api/events/<slug>/guests/<id>       remove one guest
  GET    /e/<slug>                            the event page (what the link and QR code open); never in search engines
  GET    /e/<slug>/cover.jpg                  its cover picture
  GET    /e/<slug>/logo.png                   the owner's logo (Premium design)
  GET    /e/<slug>/event.ics                  "Add to calendar"
  POST   /api/e/<slug>/join                   join {name, email, phone, people, note, answers, token}
  GET    /e/pass?t=<token>                    the guest's event card (picture and PDF), with a QR code of this link
  GET    /e/cancel?t=<token>                  the "Can't come" link from the guest's email
  POST   /api/e/cancel                        {token}

Plans: on Basic a new event costs a credit (usage.py; deleting one doesn't
give it back); Premium has no limit. Every event's details can be changed
event_edits times, on every plan. Guests aren't limited by the plan.

Guests' details are deleted KEEP_GUESTS_DAYS after the event (forget_old_guests,
hourly in the background); the event keeps how many people came.

Against spam, as for "Share your details": a signed form token that is neither
too new nor too old, a field that only programs fill in, links are refused, and
limits per visitor and per event.

The online link isn't on the event page: guests get it when they join, and in
their email. The contact details and the owner's Softcard profile are shown on
the page, for questions.
"""

import hashlib
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

from flask import Blueprint, Flask, Response, abort, current_app, jsonify, redirect, render_template, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from . import repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .contacts import LINK_RE
from .mailer import send_email
from .photo import process_cover, process_logo
from .spreadsheet import MIME, xlsx
from .validation import (ValidationError, check_text, normalize_text, validate_email, validate_multiline, validate_phone,
                         validate_url)

bp = Blueprint("events", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
LOCAL_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$")         # <input type="datetime-local">
TITLE_LIMIT, HOST_LIMIT, PLACE_LIMIT, DESCRIPTION_LIMIT = 120, 80, 200, 3000
NAME_LIMIT, NOTE_LIMIT = 80, 500
VENUE_LIMIT, PRICE_LIMIT, INFO_LIMIT, ANSWER_LIMIT = 120, 80, 200, 300
AGENDA_MAX, AGENDA_TIME_LIMIT, AGENDA_TITLE_LIMIT = 10, 20, 120
QUESTIONS_MAX, QUESTION_LIMIT = 3, 120
KINDS = {"in_person": "In person", "online": "Online", "both": "In person and online"}
INFO = (("dress_code", "Dress code"), ("bring", "What to bring"), ("parking", "Parking"))
PEOPLE_MAX = 10                     # people one guest can bring, with themselves
MAX_PEOPLE_LIMIT = 100_000
GUESTS_KEPT_MAX = 5000              # per event, against abuse
KEEP_GUESTS_DAYS = 90
FORM_MIN_SECONDS, FORM_MAX_SECONDS = 2, 24 * 3600
CSP_EVENT = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
             "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
CLEANUP_EVERY = 3600


def base_url() -> str:
    return current_app.config["PUBLIC_BASE_URL"].rstrip("/") or request.host_url.rstrip("/")


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="event-join")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ times

def _offset_label(minutes: int) -> str:
    sign = "+" if minutes >= 0 else "-"
    h, m = divmod(abs(minutes), 60)
    return "GMT%s%d%s" % (sign, h, ":%02d" % m if m else "")


def _local(value: Optional[datetime], offset: int) -> Optional[datetime]:
    return value.astimezone(timezone(timedelta(minutes=offset))) if value else None


def _input_value(value: Optional[datetime], offset: int) -> str:
    """For <input type="datetime-local">, in the owner's time."""
    local = _local(value, offset)
    return local.strftime("%Y-%m-%dT%H:%M") if local else ""


def _day(local: datetime) -> str:
    return "%s %d %s" % (local.strftime("%a"), local.day, local.strftime("%b %Y"))


def when_text(e: Dict[str, Any]) -> str:
    """"Tue 30 Dec 2026, 18:30 - 21:00 (GMT+6)", in the owner's time."""
    start, end, label = _local(e["starts_at"], e["utc_offset"]), _local(e["ends_at"], e["utc_offset"]), _offset_label(e["utc_offset"])
    text = "%s, %s" % (_day(start), start.strftime("%H:%M"))
    if end:
        text += " - " + (end.strftime("%H:%M") if end.date() == start.date() else "%s, %s" % (_day(end), end.strftime("%H:%M")))
    return "%s (%s)" % (text, label)


def when_parts(e: Dict[str, Any]) -> Dict[str, str]:
    """For the event cards: the date, the time line, and the day, month and weekday on their own."""
    start, end, label = _local(e["starts_at"], e["utc_offset"]), _local(e["ends_at"], e["utc_offset"]), _offset_label(e["utc_offset"])
    time = start.strftime("%H:%M")
    if end:
        time += " - " + (end.strftime("%H:%M") if end.date() == start.date() else "%s, %s" % (_day(end), end.strftime("%H:%M")))
    return {"date": _day(start), "time": "%s (%s)" % (time, label), "day": str(start.day), "month": start.strftime("%b %Y"),
            "weekday": start.strftime("%A")}


def _parse_local(field: str, label: str, value: Any, offset: int, required: bool) -> Optional[datetime]:
    text = normalize_text(value)
    if not text:
        if required:
            raise ValidationError("%s is required." % label, field)
        return None
    match = LOCAL_RE.match(text)
    try:
        if not match:
            raise ValueError
        local = datetime(*(int(g) for g in match.groups()), tzinfo=timezone(timedelta(minutes=offset)))
    except ValueError:
        raise ValidationError("%s is not a valid date and time." % label, field)
    return local.astimezone(timezone.utc)


# ------------------------------------------------------------- the state

def closes_at(e: Dict[str, Any]) -> datetime:
    """Joining closes at the owner's closing time, otherwise when the event starts."""
    return e["closes_at"] or e["starts_at"]


def state(e: Dict[str, Any], now: Optional[datetime] = None) -> str:
    """open, full, closed (joining has closed) or ended."""
    now = now or datetime.now(timezone.utc)
    if (e["ends_at"] or e["starts_at"]) < now or (e.get("live_until") and e["live_until"] <= now):
        return "ended"
    if closes_at(e) <= now:
        return "closed"
    if e["max_people"] is not None and e["people"] >= e["max_people"]:
        return "full"
    return "open"


def places_left(e: Dict[str, Any]) -> Optional[int]:
    return None if e["max_people"] is None else max(0, e["max_people"] - e["people"])


def urls(e: Dict[str, Any]) -> Dict[str, str]:
    slug = e["slug"]
    return {
        "link": "%s/e/%s" % (base_url(), slug),
        "path": "/e/" + slug,
        "page": "/dashboard/events/" + slug,
        "edit": "/dashboard/events/%s/edit" % slug,
        "xlsx": "/dashboard/events/%s/guests.xlsx" % slug,
        "ics": "/e/%s/event.ics" % slug,
        "cover": "/e/%s/cover.jpg?v=%d" % (slug, int(e["updated_at"].timestamp())) if e["has_cover"] else "",
    }


def where_text(e: Dict[str, Any]) -> str:
    """The venue and address, or "Online"."""
    place = ", ".join(x for x in (e["venue"], e["place"]) if x)
    return place or ("Online" if e["online_url"] or e["kind"] == "online" else "")


def contact_view(e: Dict[str, Any], profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The contact for questions, with links. profile: the owner's profile row the event links to."""
    c = e["contact"] or {}
    out = {"name": c.get("name", ""), "email": c.get("email", ""), "phone": c.get("phone", ""),
           "whatsapp": c.get("whatsapp", ""), "tel": re.sub(r"[^0-9+]", "", c.get("phone", "")),
           "wa": "https://wa.me/" + re.sub(r"[^0-9]", "", c.get("whatsapp", "")) if c.get("whatsapp") else "",
           "profile": None}
    if profile:
        from .profiles import urls as profile_urls
        link = profile_urls(profile)["link"]
        out["profile"] = {"link": link, "handle": link.rsplit("/p/", 1)[-1]}
    out["any"] = bool(out["email"] or out["phone"] or out["whatsapp"] or out["profile"])
    return out


def view(e: Dict[str, Any], edit_limit: int) -> Dict[str, Any]:
    """What the pages show for one event."""
    info = e["info"] or {}
    return dict(e, **urls(e), when=when_text(e), state=state(e), places_left=places_left(e), where=where_text(e),
                edits_left=max(0, edit_limit - e["edits"]), day=_local(e["starts_at"], e["utc_offset"]),
                live_text=usage.until_text(e.get("live_until"), e["utc_offset"]),
                kind_label=KINDS.get(e["kind"], ""), in_person=e["kind"] != "online", online=e["kind"] != "in_person",
                extras=[(label, info[key]) for key, label in INFO if info.get(key)],
                map_url="https://www.google.com/maps/search/?api=1&query=" + quote(where_text(e))
                if e["kind"] != "online" and (e["place"] or e["venue"]) else "")


LAYOUTS = {"banner": "Banner", "split": "Split", "minimal": "Minimal"}
DEFAULT_DESIGN = {"accent": "teal", "layout": "banner"}


def design_of(e: Dict[str, Any], premium: bool) -> Dict[str, str]:
    """The event's design: the owner's choice with Premium, otherwise the standard one."""
    from .profile_schema import THEMES
    d = e.get("design") or {}
    if not premium:
        return dict(DEFAULT_DESIGN)
    return {"accent": d.get("accent") if d.get("accent") in THEMES else DEFAULT_DESIGN["accent"],
            "layout": d.get("layout") if d.get("layout") in LAYOUTS else DEFAULT_DESIGN["layout"]}


def card_data(e: Dict[str, Any], premium: bool, qr: str, label: str, guest: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What event-card.js draws: only what the event page shows (never the online link). With a guest it is the
    guest's card (the shape of a phone screen), otherwise the owner's flyer (A5)."""
    v = view(e, 0)
    return dict(when_parts(e), **design_of(e, premium), title=e["title"], host=e["host"],
                where=v["where"] if v["in_person"] else "", online=v["online"], qr=qr, label=label,
                guest=guest, logo=_logo_url(e) if premium else "", file="event-" + e["slug"], format="phone" if guest else "flyer")


def _logo_url(e: Dict[str, Any]) -> str:
    return "/e/%s/logo.png?v=%d" % (e["slug"], int(e["updated_at"].timestamp())) if e.get("has_logo") else ""


def quota(user: Dict[str, Any]) -> Dict[str, Any]:
    """The account's credits and whether it can create an event (usage.for_new)."""
    return usage.for_new(user, "event")


# ------------------------------------------------------------ validation

def validate_event(body: Dict[str, Any], creating: bool) -> Dict[str, Any]:
    offset = body.get("utc_offset")
    if not isinstance(offset, int) or isinstance(offset, bool) or not -840 <= offset <= 840:
        raise ValidationError("The time zone is missing. Reload the page, then try again.", "starts")
    d: Dict[str, Any] = {
        "title": check_text("title", "The name of the event", normalize_text(body.get("title")), TITLE_LIMIT, True),
        "host": check_text("host", "The host", normalize_text(body.get("host")), HOST_LIMIT, False),
        "place": check_text("place", "The place", normalize_text(body.get("place")), PLACE_LIMIT, False),
        "online_url": validate_url("online_url", "The online link", normalize_text(body.get("online_url"))),
        "description": validate_multiline("description", "The description", body.get("description"), DESCRIPTION_LIMIT),
        "utc_offset": offset,
        "starts_at": _parse_local("starts", "The start", body.get("starts"), offset, True),
        "ends_at": _parse_local("ends", "The end", body.get("ends"), offset, False),
        "closes_at": _parse_local("closes", "The closing time", body.get("closes"), offset, False),
    }
    if d["ends_at"] and d["ends_at"] < d["starts_at"]:
        raise ValidationError("The end must be after the start.", "ends")
    if d["closes_at"] and d["closes_at"] > (d["ends_at"] or d["starts_at"]):
        raise ValidationError("Joining must close before the event is over.", "closes")
    if creating and d["starts_at"] < datetime.now(timezone.utc):
        raise ValidationError("The start is in the past.", "starts")
    kind = body.get("kind", "in_person")
    if kind not in KINDS:
        raise ValidationError("Choose whether the event is in person, online or both.", "kind")
    d["kind"] = kind
    d["venue"] = check_text("venue", "The venue", normalize_text(body.get("venue")), VENUE_LIMIT, False)
    if kind == "online":
        d["venue"] = d["place"] = ""
    if kind == "in_person":
        d["online_url"] = ""
    d["price"] = check_text("price", "The price", normalize_text(body.get("price")), PRICE_LIMIT, False)
    d["agenda"] = _agenda(body.get("agenda"))
    info = body.get("info") if isinstance(body.get("info"), dict) else {}
    d["info"] = {key: check_text("info_" + key, label, normalize_text(info.get(key)), INFO_LIMIT, False) for key, label in INFO}
    d["info"] = {k: v for k, v in d["info"].items() if v}
    d["questions"] = _questions(body.get("questions"))
    d["phone_required"] = body.get("phone_required") is True
    c = body.get("contact") if isinstance(body.get("contact"), dict) else {}
    d["contact"] = {k: v for k, v in {
        "name": check_text("contact_name", "The contact person", normalize_text(c.get("name")), NAME_LIMIT, False),
        "email": validate_email("contact_email", "The contact email", normalize_text(c.get("email"))),
        "phone": validate_phone("contact_phone", "The contact number", normalize_text(c.get("phone")), False),
        "whatsapp": validate_phone("contact_whatsapp", "The WhatsApp number", normalize_text(c.get("whatsapp")), False),
    }.items() if v}
    if d["contact"].get("whatsapp") and len(re.sub(r"[^0-9]", "", d["contact"]["whatsapp"])) < 7:
        raise ValidationError("Enter the WhatsApp number with its country code, for example +880 1711-000000.", "contact_whatsapp")
    limit = body.get("max_people")
    if limit in (None, ""):
        d["max_people"] = None
    elif isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= MAX_PEOPLE_LIMIT:
        d["max_people"] = limit
    else:
        raise ValidationError("The number of places must be between 1 and %s, or empty for no limit."
                              % "{:,}".format(MAX_PEOPLE_LIMIT), "max_people")
    return d


def _agenda(value: Any) -> list:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > AGENDA_MAX:
        raise ValidationError("The agenda can have up to %d lines." % AGENDA_MAX, "agenda")
    out = []
    for i, item in enumerate(value):
        item = item if isinstance(item, dict) else {}
        time = check_text("agenda_%d_time" % i, "The time", normalize_text(item.get("time")), AGENDA_TIME_LIMIT, False)
        title = check_text("agenda_%d_title" % i, "The agenda line", normalize_text(item.get("title")), AGENDA_TITLE_LIMIT, False)
        if time and not title:
            raise ValidationError("Add what happens at %s." % time, "agenda_%d_title" % i)
        if title:
            out.append({"time": time, "title": title})
    return out


def _questions(value: Any) -> list:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > QUESTIONS_MAX:
        raise ValidationError("You can ask guests up to %d questions." % QUESTIONS_MAX, "questions")
    out = []
    for i, item in enumerate(value):
        item = item if isinstance(item, dict) else {}
        text = check_text("question_%d" % i, "The question", normalize_text(item.get("text")), QUESTION_LIMIT, False)
        if text:
            out.append({"text": text, "required": item.get("required") is True})
    if len({q["text"].lower() for q in out}) < len(out):
        raise ValidationError("Two questions are the same.", "questions")
    return out


def validate_guest(body: Dict[str, Any], e: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    phone_label = "Your phone number"
    out = {"name": check_text("name", "Your name", normalize_text(body.get("name")), NAME_LIMIT, True),
           "email": validate_email("email", "Your email address", normalize_text(body.get("email"))),
           "phone": validate_phone("phone", phone_label, normalize_text(body.get("phone")), bool(e and e["phone_required"])),
           "note": validate_multiline("note", "Your message", body.get("note"), NOTE_LIMIT)}
    if not out["email"]:
        raise ValidationError("Your email address is required: we send you the details and a link to cancel.", "email")
    people = body.get("people", 1)
    if not isinstance(people, int) or isinstance(people, bool) or not 1 <= people <= PEOPLE_MAX:
        raise ValidationError("You can join with 1 to %d people." % PEOPLE_MAX, "people")
    out["people"] = people
    for key in ("name", "note"):
        if LINK_RE.search(out[key]):
            raise ValidationError("Web addresses can't be sent here. Please remove the link.", key)
    answers = body.get("answers") if isinstance(body.get("answers"), list) else []
    out["answers"] = []
    for i, q in enumerate((e or {}).get("questions") or []):
        answer = check_text("answer_%d" % i, "The answer", normalize_text(answers[i] if i < len(answers) else ""),
                            ANSWER_LIMIT, q["required"])
        if LINK_RE.search(answer):
            raise ValidationError("Web addresses can't be sent here. Please remove the link.", "answer_%d" % i)
        out["answers"].append({"q": q["text"], "a": answer})
    return out


def _profile_id(user: Dict[str, Any], body: Dict[str, Any]) -> Optional[int]:
    """The owner's own profile to show on the event page, by its slug (or none)."""
    slug = body.get("profile")
    if slug in (None, ""):
        return None
    row = repo.get_own_profile(db(), user["id"], slug) if isinstance(slug, str) and SLUG_RE.match(slug) else None
    if not row:
        raise ValidationError("Choose one of your profiles.", "profile")
    return row["id"]


def _cover(body: Dict[str, Any]) -> Any:
    if body.get("cover"):
        return process_cover(body.get("cover"))
    return None if body.get("remove_cover") is True else repo.KEEP_PHOTO


# ------------------------------------------------------------- the owner

@bp.get("/dashboard/events")
@login_required
def events_page():
    user = current_user()
    limit = user["plan_info"]["event_edits"]
    items = [view(e, limit) for e in repo.list_events(db(), user["id"])]
    return render_template("app/events.html", user=user, items=items, quota=quota(user),
                           created=request.args.get("created", ""), edit_limit=limit)


def _form(user: Dict[str, Any], e: Optional[Dict[str, Any]]):
    limit = user["plan_info"]["event_edits"]
    form = None
    if e:
        form = dict(view(e, limit), starts=_input_value(e["starts_at"], e["utc_offset"]),
                    ends=_input_value(e["ends_at"], e["utc_offset"]), closes=_input_value(e["closes_at"], e["utc_offset"]))
    profiles = [{"slug": p["slug"], "label": p["data"].get("name") or p["label"], "id": p["id"]}
                for p in repo.list_profiles(db(), user["id"])]
    return render_template("app/event_edit.html", user=user, event=form, quota=quota(user), edit_limit=limit, kinds=KINDS,
                           info_fields=INFO, profiles=profiles, agenda_max=AGENDA_MAX, questions_max=QUESTIONS_MAX,
                           limits={"title": TITLE_LIMIT, "host": HOST_LIMIT, "place": PLACE_LIMIT, "description": DESCRIPTION_LIMIT,
                                   "venue": VENUE_LIMIT, "price": PRICE_LIMIT, "info": INFO_LIMIT, "name": NAME_LIMIT,
                                   "agenda_time": AGENDA_TIME_LIMIT, "agenda_title": AGENDA_TITLE_LIMIT, "question": QUESTION_LIMIT})


@bp.get("/dashboard/events/new")
@login_required
def new_event():
    user = current_user()
    if not quota(user)["enough"]:
        return redirect("/dashboard/events?quota=1")
    return _form(user, None)


@bp.get("/dashboard/events/<slug>/edit")
@login_required
def edit_event(slug: str):
    user = current_user()
    e = repo.get_own_event(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not e:
        abort(404)
    return _form(user, e)


@bp.get("/dashboard/events/<slug>")
@login_required
def event_page(slug: str):
    user = current_user()
    e = repo.get_own_event(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not e:
        abort(404)
    guests = [dict(g, tel=re.sub(r"[^0-9+]", "", g["phone"])) for g in repo.event_guests(db(), e["id"])]
    from .profile_schema import THEMES
    premium = user["plan_info"]["premium"]
    v = view(e, user["plan_info"]["event_edits"])
    return render_template("app/event.html", user=user, e=v, guests=guests, keep_days=KEEP_GUESTS_DAYS,
                           contact=contact_view(e, repo.event_profile(db(), user["id"], e["profile_id"])),
                           themes=THEMES, layouts=LAYOUTS, design=design_of(e, premium), saved_design=e["design"] or {},
                           card=card_data(e, premium, v["link"], "SCAN TO JOIN"), logo_url=_logo_url(e))


@bp.get("/dashboard/events/<slug>/guests.xlsx")
@login_required
def guests_spreadsheet(slug: str):
    user = current_user()
    e = repo.get_own_event(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not e:
        abort(404)
    if not user["plan_info"]["premium"]:
        return redirect("/account#plan")
    guests = repo.event_guests(db(), e["id"])
    asked = [q["text"] for q in e["questions"]]                 # today's questions, then older ones that guests answered
    for g in guests:
        asked += [a["q"] for a in g["answers"] if a["q"] not in asked]

    def row(g):
        answers = {a["q"]: a["a"] for a in g["answers"]}
        return ((g["name"], g["email"], g["phone"], str(g["people"]), g["note"]) + tuple(answers.get(q, "") for q in asked)
                + (g["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M"),))
    data = xlsx("Guests", (("Name", 28), ("Email", 32), ("Phone", 20), ("People", 8), ("Message", 50))
                + tuple((q, 30) for q in asked) + (("Joined (UTC)", 18),), (row(g) for g in guests))
    resp = Response(data, mimetype=MIME)
    resp.headers["Content-Disposition"] = 'attachment; filename="softcard-guests-%s.xlsx"' % slug
    return resp


def _body() -> Optional[Dict[str, Any]]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


@bp.post("/api/events")
@api_login_required
def api_create():
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    try:
        d = validate_event(body, True)
        d["live_until"] = usage.live_until(user, "event")
        usage.check_live(d["starts_at"], d["ends_at"], d["live_until"], "event", d["utc_offset"])
        d["profile_id"] = _profile_id(user, body)
        cover = process_cover(body["cover"]) if body.get("cover") else None
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    try:
        e = repo.create_event(db(), user["id"], usage.cost(user, "event"), usage.free_credits(), d, cover)
    except repo.QuotaReached:
        return api_error("You have no credits left for a new event. Upgrade to Premium to create as many as you like.", 403)
    if body.get("notify") is False:
        repo.set_event_notify(db(), user["id"], e["slug"], False)
    current_app.logger.info("user %s created event %s", user["id"], e["slug"])
    return jsonify(slug=e["slug"], page=urls(e)["page"], link=urls(e)["link"]), 201


@bp.put("/api/events/<slug>")
@api_login_required
def api_update(slug: str):
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    old = repo.get_own_event(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not old:
        return api_error("This event does not exist.", 404)
    try:
        d = validate_event(body, False)
        usage.check_live(d["starts_at"], d["ends_at"], old["live_until"], "event", d["utc_offset"])
        d["profile_id"] = _profile_id(user, body)
        cover = _cover(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    limit = user["plan_info"]["event_edits"]
    e = repo.update_event(db(), user["id"], slug, limit, d, cover)
    if e is None:
        return api_error("This event does not exist.", 404)
    if e == "limit":
        return api_error("This event has been changed %d times, which is the most. It can't be changed again." % limit, 403)
    return jsonify(slug=slug, page=urls(e)["page"], edits_left=max(0, limit - e["edits"]))


@bp.put("/api/events/<slug>/notify")
@api_login_required
def api_notify(slug: str):
    body = _body()
    on = body.get("on") if body else None
    if not isinstance(on, bool):
        return api_error("Invalid request.", 400)
    if not SLUG_RE.match(slug) or not repo.set_event_notify(db(), current_user()["id"], slug, on):
        return api_error("This event does not exist.", 404)
    return jsonify(on=on)


@bp.put("/api/events/<slug>/design")
@api_login_required
def api_design(slug: str):
    from .profile_schema import THEMES
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    if not SLUG_RE.match(slug) or not repo.get_own_event(db(), user["id"], slug):
        return api_error("This event does not exist.", 404)
    if not user["plan_info"]["premium"]:
        return api_error("Event designs are part of Premium.", 403)
    if body.get("accent") not in THEMES:
        return api_error("Choose one of the colours.", 400, "accent")
    if body.get("layout") not in LAYOUTS:
        return api_error("Choose one of the layouts.", 400, "layout")
    try:
        logo = (process_logo(body["logo"], "logo", 600, 250_000, "The logo") if body.get("logo")
                else None if body.get("remove_logo") is True else repo.KEEP_PHOTO)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    e = repo.set_event_design(db(), user["id"], slug, {"accent": body["accent"], "layout": body["layout"]}, logo)
    return jsonify(design=design_of(e, True), logo=_logo_url(e))


@bp.delete("/api/events/<slug>")
@api_login_required
def api_delete(slug: str):
    user = current_user()
    if not SLUG_RE.match(slug) or not repo.delete_event(db(), user["id"], slug):
        return api_error("This event does not exist.", 404)
    current_app.logger.info("user %s deleted event %s", user["id"], slug)
    return jsonify(deleted=True)


@bp.delete("/api/events/<slug>/guests/<int:guest_id>")
@api_login_required
def api_delete_guest(slug: str, guest_id: int):
    if not SLUG_RE.match(slug) or not repo.delete_guest(db(), current_user()["id"], slug, guest_id):
        return api_error("This guest does not exist.", 404)
    return jsonify(deleted=True)


# ---------------------------------------------------------------- public

def _public(slug: str) -> Dict[str, Any]:
    e = repo.get_public_event(db(), slug) if SLUG_RE.match(slug) else None
    if not e:
        abort(404)
    return e


def _private(resp: Response) -> Response:
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "private, no-cache"
    resp.headers["Referrer-Policy"] = "no-referrer"         # the link is private: don't send it to other sites
    return resp


@bp.get("/e/<slug>")
def public_event(slug: str):
    e = _public(slug)
    v = view(e, 0)
    resp = Response(render_template("event_public.html", e=v, guest_email=usage.email_on("event_joined"), people_max=PEOPLE_MAX,
                                    design=design_of(e, e["premium"]), parts=when_parts(e),
                                    logo_url=_logo_url(e) if e["premium"] else "",
                                    contact=contact_view(e, repo.event_profile(db(), e["user_id"], e["profile_id"])),
                                    token=_signer().dumps(slug) if v["state"] == "open" else ""))
    resp.headers["Content-Security-Policy"] = CSP_EVENT
    return _private(resp)


@bp.get("/e/<slug>/cover.jpg")
def cover(slug: str):
    row = repo.get_event_cover(db(), slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    resp = Response(bytes(row["cover"]), mimetype="image/jpeg")
    resp.set_etag("%s-%d" % (slug, int(row["updated_at"].timestamp())))
    resp = _private(resp)
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable" if request.args.get("v") else "private, max-age=300"
    return resp.make_conditional(request)


@bp.get("/e/<slug>/logo.png")
def logo(slug: str):
    row = repo.get_event_logo(db(), slug) if SLUG_RE.match(slug) else None
    if not row:
        abort(404)
    resp = _private(Response(bytes(row["logo"]), mimetype="image/png"))
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable" if request.args.get("v") else "private, max-age=300"
    return resp


def _ics_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


@bp.get("/e/<slug>/event.ics")
def calendar_file(slug: str):
    e = _public(slug)
    link = urls(e)["link"]
    end = e["ends_at"] or e["starts_at"] + timedelta(hours=1)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Softcard//Events//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", "UID:%s@softcard-events" % e["slug"], "DTSTAMP:" + _ics_time(datetime.now(timezone.utc)),
             "DTSTART:" + _ics_time(e["starts_at"]), "DTEND:" + _ics_time(end), "SUMMARY:" + _ics_text(e["title"]),
             "DESCRIPTION:" + _ics_text((e["description"] + "\n\n" if e["description"] else "") + link)]
    if where_text(e) and where_text(e) != "Online":
        lines.append("LOCATION:" + _ics_text(where_text(e)))
    lines += ["URL:" + link, "END:VEVENT", "END:VCALENDAR"]
    resp = Response("\r\n".join(lines) + "\r\n", mimetype="text/calendar")
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    resp.headers["Content-Disposition"] = 'attachment; filename="event-%s.ics"' % e["slug"]
    return _private(resp)


def _check_token(slug: str, token: Any) -> Optional[Tuple[str, int]]:
    """None if the form token is good, otherwise (message, status)."""
    try:
        signed, since = _signer().loads(token if isinstance(token, str) else "", max_age=FORM_MAX_SECONDS, return_timestamp=True)
        if signed != slug:
            raise BadSignature("another event")
    except SignatureExpired:
        return "This page has been open for a long time. Reload it, then try again.", 400
    except BadSignature:
        return "Please reload the page, then try again.", 400
    if (datetime.now(timezone.utc) - since).total_seconds() < FORM_MIN_SECONDS:
        return "Please wait a moment, then send it again.", 429
    return None


@bp.post("/api/e/<slug>/join")
def api_join(slug: str):
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    e = repo.get_public_event(db(), slug) if SLUG_RE.match(slug) else None
    if not e:
        return api_error("This event does not exist.", 404)
    if body.get("company_site"):                       # people can't see this field
        return jsonify(joined=True)
    now_state = state(e)
    if now_state in ("closed", "ended"):
        return api_error("Joining this event has closed.", 409)
    if now_state == "full":
        return api_error("This event is full.", 409)
    try:
        guest = validate_guest(body, e)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    problem = _check_token(slug, body.get("token"))
    if problem:
        return api_error(*problem)
    if limited("event_visitor", client_ip()) or limited("event_join", str(e["id"])):
        return api_error("Too many people joined at once. Please try again later.", 429)
    token, pass_token = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    result = repo.add_guest(db(), e["id"], guest, _hash(token), GUESTS_KEPT_MAX, _hash(pass_token))
    if result == "again":
        return api_error("This email address has already joined. Look for our email with the details.", 409, "email")
    if result in ("full", "kept_max"):
        left = places_left(repo.get_public_event(db(), slug) or e)
        if left:
            return api_error("Only %d place%s left. Join with fewer people." % (left, "" if left == 1 else "s"), 409, "people")
        return api_error("This event is full.", 409)
    current_app.logger.info("event %s: somebody joined", slug)
    v = view(e, 0)
    emailed = usage.email_on("event_joined")
    if emailed:
        send_email(guest["email"], "event_joined", title=e["title"], when=v["when"], place=v["where"] if v["in_person"] else "",
                   online_url=e["online_url"],
                   host=e["host"], people=guest["people"], name=guest["name"], event_url=v["link"],
                   calendar_url=base_url() + v["ics"], cancel_url="%s/e/cancel?t=%s" % (base_url(), quote(token)),
                   pass_url=pass_url(pass_token))
    if e["notify"] and usage.email_on("event_guest") and not limited("event_email", str(e["user_id"])):
        owner = repo.get_user(db(), e["user_id"])
        if owner:
            send_email(owner["email"], "event_guest", name=guest["name"], people=guest["people"], title=e["title"],
                       total=e["people"] + guest["people"], page_url=base_url() + v["page"])
    return jsonify(joined=True, online_url=e["online_url"] if v["online"] else "", pass_url=pass_url(pass_token), emailed=emailed)


def pass_url(token: str) -> str:
    return "%s/e/pass?t=%s" % (base_url(), quote(token))


@bp.get("/e/pass")
def pass_page():
    """The guest's event card: its QR code is this link, so it can be used at the door later."""
    from .profile_schema import THEMES
    token = request.args.get("t", "")
    row = repo.guest_by_pass(db(), _hash(token)) if 10 < len(token) < 100 else None
    if not row:
        resp = Response(render_template("event_pass.html", e=None), status=404)
    else:
        v = view(row, 0)
        guest = {"name": row["guest_name"], "people": row["guest_people"]}
        resp = Response(render_template("event_pass.html", e=v, guest=guest, themes=THEMES,
                                        card=card_data(row, row["premium"], pass_url(token), "GUEST CARD", guest)))
    resp.headers["Content-Security-Policy"] = CSP_EVENT
    return _private(resp)


@bp.get("/e/cancel")
def cancel_page():
    token = request.args.get("t", "")
    guest = repo.guest_by_cancel(db(), _hash(token)) if 10 < len(token) < 100 else None
    resp = Response(render_template("event_cancel.html", guest=guest, token=token if guest else ""))
    resp.headers["Content-Security-Policy"] = CSP_EVENT
    return _private(resp)


@bp.post("/api/e/cancel")
def api_cancel():
    body = _body()
    token = body.get("token") if body else None
    if not isinstance(token, str) or not 10 < len(token) < 100:
        return api_error("Invalid request.", 400)
    if limited("event_visitor", client_ip()):
        return api_error("Too many tries. Please try again later.", 429)
    if not repo.cancel_guest(db(), _hash(token)):
        return api_error("This link has already been used, or the event was deleted.", 404)
    return jsonify(canceled=True)


# ------------------------------------------------------------ background

def forget_old_guests() -> int:
    removed = repo.forget_old_guests(db(), KEEP_GUESTS_DAYS)
    if removed:
        current_app.logger.info("deleted the details of %d guests of past events", removed)
    return removed


def start(app: Flask) -> None:
    """Delete old guests' details every hour."""
    def loop() -> None:
        while not stop.wait(CLEANUP_EVERY):
            try:
                with app.app_context():
                    forget_old_guests()
            except Exception:
                app.logger.exception("could not delete the guests of past events")

    stop = threading.Event()
    threading.Thread(target=loop, name="event-guests", daemon=True).start()
