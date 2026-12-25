"""Events: the owner creates an event and shares its private link; guests join without an account.

  GET    /dashboard/events                    the owner's events, and how many of the plan's events are used
  GET    /dashboard/events/new                form for a new event
  GET    /dashboard/events/<slug>             one event: link, QR code and the guests
  GET    /dashboard/events/<slug>/edit        form to change it (EDIT_LIMIT times)
  GET    /dashboard/events/<slug>/guests.xlsx the guests as a spreadsheet (Premium)
  POST   /api/events                          create  {title, host, starts, ends, closes, utc_offset, place, online_url,
                                                       description, max_people, cover, notify}
  PUT    /api/events/<slug>                   change the details (same fields; remove_cover)
  PUT    /api/events/<slug>/notify            email the owner when somebody joins? {on}
  DELETE /api/events/<slug>                   delete the event and its guests
  DELETE /api/events/<slug>/guests/<id>       remove one guest
  GET    /e/<slug>                            the event page (what the link and QR code open); never in search engines
  GET    /e/<slug>/cover.jpg                  its cover picture
  GET    /e/<slug>/event.ics                  "Add to calendar"
  POST   /api/e/<slug>/join                   join {name, email, phone, people, note, token}
  GET    /e/cancel?t=<token>                  the "Can't come" link from the guest's email
  POST   /api/e/cancel                        {token}

Plans: Basic may create the plan's event_quota events in total (deleting one
doesn't give it back); Premium has no limit. Every event's details can be
changed event_edits times, on every plan. Guests aren't limited by the plan.

Guests' details are deleted KEEP_GUESTS_DAYS after the event (forget_old_guests,
hourly in the background); the event keeps how many people came.

Against spam, as for "Share your details": a signed form token that is neither
too new nor too old, a field that only programs fill in, links are refused, and
limits per visitor and per event.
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

from . import repo
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .contacts import LINK_RE
from .mailer import send_email
from .photo import process_cover
from .spreadsheet import MIME, xlsx
from .validation import (ValidationError, check_text, normalize_text, validate_email, validate_multiline, validate_phone,
                         validate_url)

bp = Blueprint("events", __name__)

SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
LOCAL_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$")         # <input type="datetime-local">
TITLE_LIMIT, HOST_LIMIT, PLACE_LIMIT, DESCRIPTION_LIMIT = 120, 80, 200, 3000
NAME_LIMIT, NOTE_LIMIT = 80, 500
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
    if (e["ends_at"] or e["starts_at"]) < now:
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


def view(e: Dict[str, Any], edit_limit: int) -> Dict[str, Any]:
    """What the pages show for one event."""
    return dict(e, **urls(e), when=when_text(e), state=state(e), places_left=places_left(e),
                edits_left=max(0, edit_limit - e["edits"]), day=_local(e["starts_at"], e["utc_offset"]))


def quota(user: Dict[str, Any]) -> Dict[str, Any]:
    """How many events the account may still create (left None = no limit)."""
    total = user["plan_info"]["event_quota"]
    used = repo.events_created(db(), user["id"])
    return {"total": total, "used": used, "left": None if total is None else max(0, total - used)}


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
    limit = body.get("max_people")
    if limit in (None, ""):
        d["max_people"] = None
    elif isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= MAX_PEOPLE_LIMIT:
        d["max_people"] = limit
    else:
        raise ValidationError("The number of places must be between 1 and %s, or empty for no limit."
                              % "{:,}".format(MAX_PEOPLE_LIMIT), "max_people")
    return d


def validate_guest(body: Dict[str, Any]) -> Dict[str, Any]:
    out = {"name": check_text("name", "Your name", normalize_text(body.get("name")), NAME_LIMIT, True),
           "email": validate_email("email", "Your email address", normalize_text(body.get("email"))),
           "phone": validate_phone("phone", "Your phone number", normalize_text(body.get("phone")), False),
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
    return out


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
    return render_template("app/event_edit.html", user=user, event=form, quota=quota(user), edit_limit=limit,
                           limits={"title": TITLE_LIMIT, "host": HOST_LIMIT, "place": PLACE_LIMIT, "description": DESCRIPTION_LIMIT})


@bp.get("/dashboard/events/new")
@login_required
def new_event():
    user = current_user()
    if quota(user)["left"] == 0:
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
    return render_template("app/event.html", user=user, e=view(e, user["plan_info"]["event_edits"]), guests=guests,
                           keep_days=KEEP_GUESTS_DAYS)


@bp.get("/dashboard/events/<slug>/guests.xlsx")
@login_required
def guests_spreadsheet(slug: str):
    user = current_user()
    e = repo.get_own_event(db(), user["id"], slug) if SLUG_RE.match(slug) else None
    if not e:
        abort(404)
    if not user["plan_info"]["premium"]:
        return redirect("/account#plan")
    data = xlsx("Guests", (("Name", 28), ("Email", 32), ("Phone", 20), ("People", 8), ("Message", 50), ("Joined (UTC)", 18)),
                ((g["name"], g["email"], g["phone"], str(g["people"]), g["note"],
                  g["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")) for g in repo.event_guests(db(), e["id"])))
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
        cover = process_cover(body["cover"]) if body.get("cover") else None
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    try:
        e = repo.create_event(db(), user["id"], user["plan_info"]["event_quota"], d, cover)
    except repo.QuotaReached:
        return api_error("You have created the %d events of the Basic plan. Upgrade to Premium to create more."
                         % user["plan_info"]["event_quota"], 403)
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
    if not SLUG_RE.match(slug) or not repo.get_own_event(db(), user["id"], slug):
        return api_error("This event does not exist.", 404)
    try:
        d = validate_event(body, False)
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
    resp = Response(render_template("event_public.html", e=v, branding=not e["premium"], people_max=PEOPLE_MAX,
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
    if e["place"] or e["online_url"]:
        lines.append("LOCATION:" + _ics_text(e["place"] or e["online_url"]))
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
        guest = validate_guest(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    problem = _check_token(slug, body.get("token"))
    if problem:
        return api_error(*problem)
    if limited("event_visitor", client_ip()) or limited("event_join", str(e["id"])):
        return api_error("Too many people joined at once. Please try again later.", 429)
    token = secrets.token_urlsafe(24)
    result = repo.add_guest(db(), e["id"], guest, _hash(token), GUESTS_KEPT_MAX)
    if result == "again":
        return api_error("This email address has already joined. Look for our email with the details.", 409, "email")
    if result in ("full", "kept_max"):
        left = places_left(repo.get_public_event(db(), slug) or e)
        if left:
            return api_error("Only %d place%s left. Join with fewer people." % (left, "" if left == 1 else "s"), 409, "people")
        return api_error("This event is full.", 409)
    current_app.logger.info("event %s: somebody joined", slug)
    v = view(e, 0)
    send_email(guest["email"], "event_joined", title=e["title"], when=v["when"], place=e["place"], online_url=e["online_url"],
               host=e["host"], people=guest["people"], name=guest["name"], event_url=v["link"],
               calendar_url=base_url() + v["ics"], cancel_url="%s/e/cancel?t=%s" % (base_url(), quote(token)))
    if e["notify"] and not limited("event_email", str(e["user_id"])):
        owner = repo.get_user(db(), e["user_id"])
        if owner:
            send_email(owner["email"], "event_guest", name=guest["name"], people=guest["people"], title=e["title"],
                       total=e["people"] + guest["people"], page_url=base_url() + v["page"])
    return jsonify(joined=True)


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
