"""Job applications: the form on the job page, the confirm email, and the applicant's tracking page.

  POST   /api/jobs/<number>/apply          apply {name, email, phone, city, experience, education, work_history, skills,
                                                  profile_link, expected_salary, start, message, answers, agree, token}
  POST   /api/jobs/apply/resend            send the confirm email again {ticket} (RESENDS_MAX times)
  GET    /track/<code>                     the tracking page (what the link in the email and the document's QR code open)
  POST   /api/track/<code>/confirm         confirm the application (the button on the tracking page)
  POST   /api/track/<code>/withdraw        withdraw it

The owner (signed in):
  GET    /dashboard/jobs/<number>/applicants              the list: sort, filter, search, change several statuses
  GET    /dashboard/jobs/<number>/applicants.xlsx         the same list as a spreadsheet
  GET    /dashboard/jobs/<number>/applicants/<seq>        one applicant: details, status, rating, notes, history
  PUT    /api/jobs/<number>/applicants/<seq>              {status?, rating?, notes?}
  PUT    /api/jobs/<number>/applicants                    {seqs: [...], status}: several at once (no email is sent)
  DELETE /api/jobs/<number>/applicants/<seq>              delete a fake application (frees the email for the job)

An application reaches the employer once it is confirmed: the applicant opens
the link in the one email Softcard sends and presses "Confirm my application"
(a button rather than the link itself, so mail scanners that open links don't
confirm it). Unconfirmed applications are deleted after 48 hours and don't count
for "one application per email". When the confirmation emails are switched off
(Settings > Usage), or the day's emails are near the limit, no email is sent: the
application goes to the employer at once, marked "Email not confirmed", and the
page shows the tracking link right away.

The tracking code is long and random; only its hash is stored. The tracking page
shows the status, not the applicant's contact details or answers, because other
people may see the document with its QR code.

Against spam: a signed form token that is neither too new nor too old, a field
only programs fill in, and limits per visitor, per email and per job.
"""

import base64
import hashlib
import hmac
import re
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlencode

from flask import Blueprint, Flask, Response, abort, current_app, jsonify, redirect, render_template, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from . import jobs, repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .spreadsheet import MIME, xlsx
from .contacts import LINK_RE
from .mailer import send_email
from .validation import ValidationError, check_text, normalize_text, validate_email, validate_multiline, validate_phone, validate_url

bp = Blueprint("job_applications", __name__)

# status -> (what the owner sees, what the applicant sees)
STATUSES = {"new": ("New", "Application received"), "shortlisted": ("Shortlisted", "Shortlisted"),
            "invited": ("Invited", "Invited to an interview"), "interviewed": ("Interviewed", "Interview completed"),
            "selected": ("Selected", "Selected"), "hired": ("Hired", "Hired"),
            "not_selected": ("Not selected", "Not selected this time"), "withdrawn": ("Withdrawn", "Withdrawn")}
STEPS = ("new", "shortlisted", "invited", "interviewed", "selected", "hired")
NAME_LIMIT, CITY_LIMIT, SKILLS_LIMIT, MESSAGE_LIMIT, ANSWER_LIMIT, HISTORY_LIMIT = 80, 80, 300, 500, 300, 80
HISTORY_MAX, EXPERIENCE_MAX = 3, 60
KEPT_MAX = 5000                      # applications per job, against abuse
RESENDS_MAX = 2
KEEP_DAYS = 183                      # applications are deleted 6 months after the job closes
EMAIL_RESERVE = 0.8                  # confirmation emails stop at 80% of the day's email limit
FORM_MIN_SECONDS, FORM_MAX_SECONDS = 3, 24 * 3600
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{20,80}$")
CLEANUP_EVERY = 3600
CSP_TRACK = jobs.CSP_JOB

# Interviews
INTERVIEW_KINDS = {"in_person": "In person", "phone": "Phone call", "video": "Video call"}
RESPONSES = {"coming": ("Will come", "I will come"), "cannot": ("Can't come", "I can't come"),
             "other_time": ("Asks for another time", "Please suggest another time")}
PLACE_LIMIT, INTERVIEW_NOTE_LIMIT = 200, 500
CLASH_MINUTES = 30                   # "another applicant already has that time" when less than this apart
OFFSETS = (-720, -660, -600, -570, -540, -480, -420, -360, -300, -240, -210, -180, -120, -60, 0, 60, 120, 180, 210, 240, 270,
           300, 330, 345, 360, 390, 420, 480, 525, 540, 570, 600, 630, 660, 720, 765, 780, 840)

# "Update applicant": the message types (spec U.10). {date} etc. are filled in by messages().
MESSAGE_TYPES = (
    ("review", "Under review", "Your application for {title}",
     "Dear {name}, we are reviewing your application for {title}, which we received through Softcard on {applied}. "
     "We will contact you when there is news."),
    ("shortlisted", "Shortlisted", "You are shortlisted: {title}",
     "Dear {name}, good news. You are shortlisted for {title}. We will contact you soon about the next step."),
    ("invitation", "Interview invitation", "Interview invitation: {title}",
     "Dear {name}, thank you for applying for {title} through Softcard (job no. {number}, posted on {posted}). "
     "We would like to invite you to an interview on {date} at {time}, {where}.{note} "
     "Please open your tracking link and tell us if you can come."),
    ("changed", "Interview changed", "New interview time: {title}",
     "Dear {name}, your interview for {title} has changed. It is now on {date} at {time}, {where}. "
     "We are sorry for the change. Please confirm on your tracking link."),
    ("reminder", "Interview reminder", "Reminder: your interview for {title}",
     "Dear {name}, this is a reminder of your interview on {date} at {time}, {where}."),
    ("cancelled", "Interview cancelled", "Interview cancelled: {title}",
     "Dear {name}, we are sorry, but your interview on {date} at {time} is cancelled. We will contact you if there is a new date."),
    ("selected", "Selected", "You are selected: {title}",
     "Dear {name}, congratulations. You are selected for {title}. We will contact you about the next steps."),
    ("not_selected", "Not selected", "Your application for {title}",
     "Dear {name}, thank you for your interest in {title} and for the time you gave us. We are sorry to tell you that "
     "you are not selected this time. We wish you success in your search."),
    ("own", "Own message", "", "Dear {name},"),
)
MESSAGE_LABELS = {key: label for key, label, _, _ in MESSAGE_TYPES}
MESSAGE_VIA = {"mail": "email app", "gmail": "Gmail", "outlook": "Outlook", "whatsapp": "WhatsApp", "copy": "copied"}
INTERVIEW_MESSAGES = ("invitation", "changed", "reminder")
STATUS_MESSAGE = {"new": "review", "shortlisted": "shortlisted", "invited": "invitation", "interviewed": "own",
                  "selected": "selected", "hired": "own", "not_selected": "not_selected", "withdrawn": "own"}


def _signer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=salt)


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def track_code(application_id: int, resends: int) -> str:
    """The secret tracking code. Made from the app's secret key, so the owner's "Update applicant" can include
    the link again later; sending the email again (resends + 1) makes a new code and the old link stops working."""
    key = current_app.config["SECRET_KEY"]
    digest = hmac.new(key.encode("utf-8") if isinstance(key, str) else key,
                      ("job-track:%d:%d" % (application_id, resends)).encode("ascii"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _token_hash(application_id: int, resends: int) -> str:
    return _hash(track_code(application_id, resends))


def track_url(code: str) -> str:
    return "%s/track/%s" % (jobs.base_url(), quote(code))


def number_text(job_number: int, seq: int) -> str:
    """The application number: "1042-0007"."""
    return "%d-%04d" % (job_number, seq)


def form_token(number: int) -> str:
    return _signer("job-apply").dumps(number)


# ------------------------------------------------------------ validation

def _months(value: Any, field: str) -> str:
    text = normalize_text(value)
    if text and not MONTH_RE.match(text):
        raise ValidationError("Choose a month and year.", field)
    return text


def validate_application(body: Dict[str, Any], job: Dict[str, Any]) -> Dict[str, Any]:
    form = jobs.form_of(job)
    modes = form["fields"]
    out: Dict[str, Any] = {
        "name": check_text("name", "Your full name", normalize_text(body.get("name")), NAME_LIMIT, True),
        "email": validate_email("email", "Your email address", normalize_text(body.get("email"))),
        "phone": validate_phone("phone", "Your phone number", normalize_text(body.get("phone")), True),
        "city": check_text("city", "Your current city", normalize_text(body.get("city")), CITY_LIMIT, True),
    }
    if not out["email"]:
        raise ValidationError("Your email address is required.", "email")
    if len(re.sub(r"[^0-9]", "", out["phone"])) < 7:
        raise ValidationError("Enter your phone number with its country code, for example +880 1711-000000.", "phone")
    try:
        years = Decimal(str(body.get("experience")).strip())
        if not years.is_finite() or not 0 <= years <= EXPERIENCE_MAX:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        raise ValidationError("Enter your total experience in years, for example 0, 1.5 or 4.", "experience")
    out["experience"] = years.quantize(Decimal("0.1"))
    for key in ("name", "city"):
        if LINK_RE.search(out[key]):
            raise ValidationError("Web addresses can't be sent here. Please remove the link.", key)

    details: Dict[str, Any] = {}

    def want(key: str) -> Optional[str]:
        return None if modes[key] == "hidden" else modes[key]

    if want("education"):
        value = body.get("education") or ""
        if value and (value not in jobs.EDUCATION or not value):
            raise ValidationError("Choose your highest education from the list.", "education")
        if not value and modes["education"] == "required":
            raise ValidationError("Your highest education is required.", "education")
        if value:
            details["education"] = value
    if want("work_history"):
        items = body.get("work_history") if isinstance(body.get("work_history"), list) else []
        history = []
        for i, item in enumerate(items[:HISTORY_MAX]):
            item = item if isinstance(item, dict) else {}
            entry = {"title": check_text("work_%d_title" % i, "The job title", normalize_text(item.get("title")), HISTORY_LIMIT, False),
                     "company": check_text("work_%d_company" % i, "The company", normalize_text(item.get("company")), HISTORY_LIMIT, False),
                     "from": _months(item.get("from"), "work_%d_from" % i), "to": _months(item.get("to"), "work_%d_to" % i)}
            if not (entry["title"] or entry["company"]):
                continue
            if not (entry["title"] and entry["company"]):
                raise ValidationError("Give both the job title and the company.", "work_%d_%s" % (i, "company" if entry["title"] else "title"))
            if entry["from"] and entry["to"] and entry["to"] < entry["from"]:
                raise ValidationError("“To” must be after “From”.", "work_%d_to" % i)
            history.append(entry)
        if not history and modes["work_history"] == "required":
            raise ValidationError("Add at least one job you had.", "work_0_title")
        if history:
            details["work_history"] = history
    if want("skills"):
        skills = check_text("skills", "Your skills", normalize_text(body.get("skills")), SKILLS_LIMIT, modes["skills"] == "required")
        if skills:
            details["skills"] = skills
    if want("profile_link"):
        link = validate_url("profile_link", "Your profile link", normalize_text(body.get("profile_link")),
                            modes["profile_link"] == "required")
        if link:
            details["profile_link"] = link
    if want("expected_salary"):
        raw = body.get("expected_salary")
        if raw in (None, ""):
            if modes["expected_salary"] == "required":
                raise ValidationError("Your expected salary is required.", "expected_salary")
        else:
            if isinstance(raw, str) and raw.strip().isdecimal():
                raw = int(raw.strip())
            if not isinstance(raw, int) or isinstance(raw, bool) or not 0 <= raw <= jobs.SALARY_MAX:
                raise ValidationError("Enter your expected salary as a whole number.", "expected_salary")
            details["expected_salary"] = raw
    if want("start"):
        start = body.get("start") or ""
        if start and start not in jobs.START_CHOICES:
            raise ValidationError("Choose when you can start.", "start")
        if not start and modes["start"] == "required":
            raise ValidationError("Choose when you can start.", "start")
        if start:
            details["start"] = start
    if want("message"):
        message = validate_multiline("message", "Your message", body.get("message"), MESSAGE_LIMIT, modes["message"] == "required")
        if LINK_RE.search(message):
            raise ValidationError("Web addresses can't be sent in the message. Use the profile link instead.", "message")
        if message:
            details["message"] = message
    out["details"] = details

    answers = body.get("answers") if isinstance(body.get("answers"), list) else []
    out["answers"] = []
    for i, q in enumerate(form["questions"]):
        raw = answers[i] if i < len(answers) else ""
        field = "answer_%d" % i
        text = normalize_text(raw if not isinstance(raw, (int, float)) or isinstance(raw, bool) else str(raw))
        if not text:
            if q["required"]:
                raise ValidationError("Please answer: %s" % q["text"], field)
            out["answers"].append({"q": q["text"], "a": ""})
            continue
        if q["kind"] == "yesno" and text not in ("Yes", "No"):
            raise ValidationError("Choose yes or no.", field)
        if q["kind"] == "choice" and text not in q["choices"]:
            raise ValidationError("Choose one of the answers.", field)
        if q["kind"] == "number":
            try:
                if not Decimal(text).is_finite() or abs(Decimal(text)) > 10 ** 12:
                    raise InvalidOperation
            except InvalidOperation:
                raise ValidationError("Enter a number.", field)
        text = check_text(field, "The answer", text, ANSWER_LIMIT, False)
        if LINK_RE.search(text):
            raise ValidationError("Web addresses can't be sent here. Please remove the link.", field)
        out["answers"].append({"q": q["text"], "a": text})
    if body.get("agree") is not True:
        raise ValidationError("Please agree that the employer receives your details.", "agree")
    return out


# ---------------------------------------------------------------- emails

def emails_allowed() -> bool:
    """May a confirmation email go out? Off in Settings > Usage, or near the day's email limit: no."""
    if not usage.email_on("job_application"):
        return False
    per_day = repo.mailing_limit(db())
    return repo.mailing_last_day(db()) + repo.job_emails_last_day(db()) < per_day * EMAIL_RESERVE


def _send(job: Dict[str, Any], a: Dict[str, Any], code: str) -> bool:
    return send_email(a["email"], "job_apply", name=a["name"], title=job["title"], company=job["company"],
                      job_number=job["number"], number=number_text(job["number"], a["seq"]), track_url=track_url(code))


def _check_token(number: int, token: Any) -> Optional[tuple]:
    try:
        signed, since = _signer("job-apply").loads(token if isinstance(token, str) else "", max_age=FORM_MAX_SECONDS,
                                                   return_timestamp=True)
        if signed != number:
            raise BadSignature("another job")
    except SignatureExpired:
        return "This page has been open for a long time. Reload it, then try again.", 400
    except BadSignature:
        return "Please reload the page, then try again.", 400
    if (datetime.now(timezone.utc) - since).total_seconds() < FORM_MIN_SECONDS:
        return "Please wait a moment, then send it again.", 429
    return None


def _body() -> Optional[Dict[str, Any]]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


@bp.post("/api/jobs/<int:number>/apply")
def api_apply(number: int):
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    job = repo.get_public_job(db(), number) if 0 < number < jobs.NUMBER_MAX else None
    if not job or job["status"] == "draft":
        return api_error("This job does not exist.", 404)
    if body.get("company_site"):                       # people can't see this field
        return jsonify(confirm=True, email="", ticket="")
    if jobs.state(job) != "open":
        return api_error("This job no longer accepts applications.", 409)
    try:
        a = validate_application(body, job)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    problem = _check_token(number, body.get("token"))
    if problem:
        return api_error(*problem)
    if limited("job_apply_visitor", client_ip()) or limited("job_apply_email", a["email"].lower()) \
            or limited("job_apply_job", str(job["id"])):
        return api_error("Too many applications at once. Please try again later.", 429)
    emailed = emails_allowed()
    row = repo.add_application(db(), job["id"], a, _token_hash, not emailed, KEPT_MAX)
    if row == "again":
        return api_error("This email address has already been used to apply for this job.", 409, "email")
    if row == "kept_max":
        return api_error("This job has received the most applications it can take.", 409)
    if row is None:
        return api_error("This job does not exist.", 404)
    code = track_code(row["id"], row["resends"])
    current_app.logger.info("job %s: application %s (%s)", number, row["seq"], "email sent" if emailed else "no email")
    if emailed and _send(job, row, code):
        return jsonify(confirm=True, email=row["email"], ticket=_signer("job-resend").dumps(row["id"]))
    if emailed:                                         # the email failed: let it through, marked as not confirmed
        repo.confirm_application(db(), row["id"])
        db().run("UPDATE job_applications SET email_checked = false WHERE id = %s", (row["id"],))
    return jsonify(confirm=False, track_url=track_url(code), number=number_text(number, row["seq"]))


@bp.post("/api/jobs/apply/resend")
def api_resend():
    body = _body() or {}
    try:
        application_id = _signer("job-resend").loads(str(body.get("ticket") or ""), max_age=repo.UNCONFIRMED_HOURS * 3600)
    except (BadSignature, SignatureExpired):
        return api_error("Please apply again.", 400)
    if limited("job_apply_visitor", client_ip()):
        return api_error("Too many tries. Please try again later.", 429)
    row = repo.resend_application(db(), int(application_id), _token_hash, RESENDS_MAX)
    if not row:
        return api_error("The email can't be sent again. Check your spam folder, or apply again with the right address.", 409)
    job = repo.get_job_by_id(db(), row["job_id"])
    _send(job, row, track_code(row["id"], row["resends"]))
    return jsonify(sent=True, left=RESENDS_MAX - row["resends"])


# ------------------------------------------------------------- tracking

def applicant_timeline(events: List[Dict[str, Any]], current: str) -> List[Dict[str, Any]]:
    """The statuses the applicant sees, with dates. A status the owner corrected away from isn't shown."""
    dates: Dict[str, datetime] = {}
    for e in events:
        if e["kind"] == "status":
            dates[e["status"]] = e["created_at"]
    if current in STEPS:
        shown = [s for s in STEPS[:STEPS.index(current) + 1] if s in dates or s == "new"]
    else:
        reached = [s for s in STEPS if s in dates]
        shown = reached + [current]
    return [{"status": s, "label": STATUSES[s][1], "at": dates.get(s), "current": s == current} for s in shown]


def _application(code: str) -> Optional[Dict[str, Any]]:
    if not CODE_RE.match(code):
        return None
    return repo.application_by_token(db(), _hash(code))


def document_data(job: Dict[str, Any], v: Dict[str, Any], a: Dict[str, Any], code: str) -> Dict[str, Any]:
    """What job-document.js draws on the A4 application document."""
    d = a["details"] or {}
    rows = [("Full name", a["name"]), ("Email", a["email"]), ("Phone", a["phone"]), ("Current city", a["city"]),
            ("Total experience", "%s year%s" % (_years(a["experience"]), "" if a["experience"] == 1 else "s"))]
    if d.get("education"):
        rows.append(("Highest education", jobs.EDUCATION.get(d["education"], "")))
    for i, w in enumerate(d.get("work_history") or []):
        when = " – ".join(x for x in (_month(w["from"]), _month(w["to"]) or ("now" if w["from"] else "")) if x)
        rows.append(("Work history" if i == 0 else "", "%s, %s%s" % (w["title"], w["company"], " (%s)" % when if when else "")))
    if d.get("skills"):
        rows.append(("Skills", d["skills"]))
    if d.get("profile_link"):
        rows.append(("Profile link", d["profile_link"]))
    if d.get("expected_salary") is not None:
        rows.append(("Expected salary", "%s %s %s" % (job["currency"], "{:,}".format(d["expected_salary"]),
                                                     jobs.PERIODS.get(job["salary_period"], ""))))
    if d.get("start"):
        rows.append(("Can start", jobs.START_CHOICES.get(d["start"], "")))
    for ans in a["answers"] or []:
        rows.append((ans["q"], ans["a"] or "–"))
    if d.get("message"):
        rows.append(("Message", d["message"]))
    applied = a["confirmed_at"] or a["created_at"]
    return {"number": number_text(job["number"], a["seq"]), "applied": jobs.day_text(applied, job["utc_offset"]),
            "job": [("Job", "%s (job no. %d)" % (job["title"], job["number"])), ("Company", job["company"]),
                    ("Location", v["location"]), ("Job type", v["type_label"]), ("Salary", v["salary"]),
                    ("Posted", v["posted_day"]), ("Last date", v["until_text"]), ("Job page", v["link"])],
            "applicant": rows, "qr": track_url(code), "file": "application-" + number_text(job["number"], a["seq"])}


def _years(value: Any) -> str:
    text = format(Decimal(value).normalize(), "f")
    return text


def _month(value: str) -> str:
    if not value:
        return ""
    return datetime.strptime(value, "%Y-%m").strftime("%b %Y")


@bp.get("/track/<code>")
def track_page(code: str):
    if limited("job_track", client_ip()):
        abort(429)
    a = _application(code)
    if not a:
        resp = Response(render_template("job_track.html", a=None), status=404)
        return jobs._page_headers(resp)
    job = repo.get_job_by_id(db(), a["job_id"])
    user = current_user()
    if user and user["id"] == job["user_id"] and a["confirmed_at"]:
        return redirect("/dashboard/jobs/%d/applicants/%d" % (job["number"], a["seq"]))
    v = jobs.view(job, 0)
    profile = repo.event_profile(db(), job["user_id"], job["profile_id"])
    events = repo.application_events(db(), a["id"]) if a["confirmed_at"] else []
    resp = Response(render_template(
        "job_track.html", a=a, j=v, code=code, number=number_text(job["number"], a["seq"]),
        status_label=STATUSES[a["status"]][1], timeline=applicant_timeline(events, a["status"]),
        applied=jobs.day_text(a["confirmed_at"] or a["created_at"], job["utc_offset"]),
        contact=jobs.contact_view(job, profile, False),
        interview=interview_view(repo.latest_interview(db(), a["id"]), code, "Interview: %s, %s" % (job["title"], job["company"]))
        if a["confirmed_at"] else None, responses=RESPONSES,
        document=document_data(job, v, a, code) if a["confirmed_at"] else None))
    resp.headers["Referrer-Policy"] = "no-referrer"
    return jobs._page_headers(resp)


@bp.post("/api/track/<code>/confirm")
def api_confirm(code: str):
    if limited("job_track", client_ip()):
        return api_error("Too many tries. Please try again later.", 429)
    a = _application(code)
    if not a:
        return api_error("This link doesn't work any more. Please apply again.", 404)
    result = repo.confirm_application(db(), a["id"])
    if result == "again":
        return api_error("This email address has already been used to apply for this job.", 409)
    if result == "ok":
        current_app.logger.info("job application %s confirmed", a["id"])
    return jsonify(confirmed=True)


@bp.post("/api/track/<code>/withdraw")
def api_withdraw(code: str):
    if limited("job_track", client_ip()):
        return api_error("Too many tries. Please try again later.", 429)
    a = _application(code)
    if not a or not a["confirmed_at"]:
        return api_error("This application doesn't exist.", 404)
    if not repo.withdraw_application(db(), a["id"]):
        return api_error("This application can't be withdrawn any more.", 409)
    return jsonify(withdrawn=True)


@bp.post("/api/track/<code>/interview")
def api_answer(code: str):
    if limited("job_track", client_ip()):
        return api_error("Too many tries. Please try again later.", 429)
    a = _application(code)
    body = _body() or {}
    if not a or not a["confirmed_at"]:
        return api_error("This application doesn't exist.", 404)
    if body.get("response") not in RESPONSES:
        return api_error("Choose an answer.", 400)
    result = repo.answer_interview(db(), a["id"], body["response"], RESPONSES[body["response"]][1])
    if result == "past":
        return api_error("The interview time has passed. Please contact the employer.", 409)
    if result != "ok":
        return api_error("There is no interview to answer any more. Reload the page.", 409)
    return jsonify(answered=True)


@bp.get("/track/<code>/interview.ics")
def interview_calendar(code: str):
    if limited("job_track", client_ip()):
        abort(429)
    a = _application(code)
    iv = repo.latest_interview(db(), a["id"]) if a and a["confirmed_at"] else None
    if not iv or iv["cancelled_at"]:
        abort(404)
    job = repo.get_job_by_id(db(), a["job_id"])
    from .events import _ics_text, _ics_time
    where = iv["place"] if iv["kind"] != "video" else iv["link"]
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Softcard//Jobs//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", "UID:interview-%d@softcard-jobs" % iv["id"], "DTSTAMP:" + _ics_time(datetime.now(timezone.utc)),
             "DTSTART:" + _ics_time(iv["starts_at"]), "DTEND:" + _ics_time(iv["starts_at"] + timedelta(hours=1)),
             "SUMMARY:" + _ics_text("Interview: %s, %s" % (job["title"], job["company"])),
             "DESCRIPTION:" + _ics_text("%s%s\n\n%s" % (INTERVIEW_KINDS[iv["kind"]], ("\n" + iv["note"]) if iv["note"] else "",
                                                         track_url(code)))]
    if where:
        lines.append("LOCATION:" + _ics_text(where))
    lines += ["END:VEVENT", "END:VCALENDAR"]
    resp = Response("\r\n".join(lines) + "\r\n", mimetype="text/calendar")
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    resp.headers["Content-Disposition"] = 'attachment; filename="interview.ics"'
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


# --------------------------------------------------------------- the owner

SORTS = {"applied": "Applied on", "name": "Name", "experience": "Experience", "salary": "Expected salary", "start": "Can start",
         "city": "City", "rating": "Rating", "status": "Status"}
START_ORDER = {key: i for i, key in enumerate(jobs.START_CHOICES)}
NOTES_LIMIT = 2000


def _names(names: List[str]) -> str:
    return names[0] if len(names) == 1 else "%s and %s" % (", ".join(names[:-1]), names[-1])


def _where(iv: Dict[str, Any]) -> str:
    if iv["kind"] == "in_person":
        return iv["place"]
    if iv["kind"] == "video":
        return "by video call: " + iv["link"]
    return "by phone" + (" (%s)" % iv["place"] if iv["place"] else "")


def _interview_words(iv: Dict[str, Any]) -> str:
    return "%s, %s" % (jobs.day_text(iv["starts_at"], iv["utc_offset"]), _where(iv))


def interview_view(iv: Optional[Dict[str, Any]], code: str, title: str = "Interview") -> Optional[Dict[str, Any]]:
    """An interview with its texts. code: the applicant's tracking code (for the calendar file), or ""."""
    if not iv:
        return None
    local = jobs._local(iv["starts_at"], iv["utc_offset"])
    text = jobs.day_text(iv["starts_at"], iv["utc_offset"])
    end = iv["starts_at"] + timedelta(hours=1)
    stamp = lambda t: t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return dict(iv, when=text, day=text.split(",")[0], time=text.split(", ", 1)[1] if ", " in text else "",
                kind_label=INTERVIEW_KINDS[iv["kind"]], where=_where(iv), local_value=local.strftime("%Y-%m-%dT%H:%M"),
                past=iv["starts_at"] <= datetime.now(timezone.utc),
                answer=RESPONSES[iv["response"]] if iv["response"] else None,
                ics="/track/%s/interview.ics" % quote(code) if code else "",
                google="https://calendar.google.com/calendar/render?" + urlencode(
                    {"action": "TEMPLATE", "text": title, "dates": "%s/%s" % (stamp(iv["starts_at"]), stamp(end)),
                     "details": iv["note"], "location": iv["place"] if iv["kind"] == "in_person" else iv["link"]}))


def messages(job: Dict[str, Any], v: Dict[str, Any], a: Dict[str, Any], iv: Optional[Dict[str, Any]],
             contact: Dict[str, Any], link: str) -> Dict[str, Any]:
    """The "Update applicant" messages, filled in, and which one fits the applicant's status now."""
    active = iv if iv and not iv["cancelled_at"] else None
    values = {"name": a["name"], "title": job["title"], "number": job["number"], "posted": v["posted_day"],
              "applied": a["applied_day"], "date": "", "time": "", "where": "", "note": ""}
    if iv:
        values.update(date=iv["day"], time=iv["time"], where=iv["where"], note=(" " + iv["note"]) if iv["note"] else "")
    who = ", ".join(x for x in (contact["name"], job["company"]) if x)
    reach = " ".join(x for x in (contact["email"], contact["phone"], ("WhatsApp " + contact["whatsapp"]) if contact["whatsapp"] else "",
                                 contact["profile"]["link"] if contact["profile"] else "") if x)
    footer = "\n\n" + "\n".join(x for x in ("Track your application: " + link, who, reach) if x)
    types = []
    for key, label, subject, text in MESSAGE_TYPES:
        if key in INTERVIEW_MESSAGES and not active or key == "cancelled" and not (iv and iv["cancelled_at"]):
            continue
        types.append({"key": key, "label": label, "subject": subject.format(**values),
                      "body": text.format(**values) + ("\n\n" if key == "own" else "") + footer})
    default = STATUS_MESSAGE.get(a["status"], "own")
    keys = [t["key"] for t in types]
    return {"types": types, "default": default if default in keys else "own", "email": a["email"],
            "whatsapp": re.sub(r"[^0-9]", "", a["phone"])}


def _owner_job(number: int) -> Dict[str, Any]:
    user = current_user()
    job = repo.get_own_job(db(), user["id"], number) if 0 < number < jobs.NUMBER_MAX else None
    if not job:
        abort(404)
    return job


def row_view(a: Dict[str, Any], job: Dict[str, Any]) -> Dict[str, Any]:
    d = a["details"] or {}
    interview = ""
    if a.get("interview_at"):
        interview = jobs.day_text(a["interview_at"], a["interview_offset"])
    return dict(a, number=number_text(job["number"], a["seq"]), status_label=STATUSES[a["status"]][0],
                years=_years(a["experience"]), salary=d.get("expected_salary"),
                start_label=jobs.START_CHOICES.get(d.get("start", ""), ""), education_label=jobs.EDUCATION.get(d.get("education", ""), ""),
                applied_day=jobs.day_text(a["confirmed_at"], job["utc_offset"], False), interview=interview,
                answers_by_q={x["q"]: x["a"] for x in a["answers"] or []},
                tel=re.sub(r"[^0-9+]", "", a["phone"]), wa="https://wa.me/" + re.sub(r"[^0-9]", "", a["phone"]))


def _filters(args: Any, job: Dict[str, Any]) -> Dict[str, Any]:
    form = jobs.form_of(job)
    f = {"status": args.get("status", "") if args.get("status", "") in STATUSES else "",
         "exp": args.get("exp", "") if args.get("exp", "").isdecimal() else "",
         "edu": args.get("edu", "") if args.get("edu", "") in jobs.EDUCATION else "",
         "q": normalize_text(args.get("q", ""))[:100],
         "sort": args.get("sort", "applied") if args.get("sort", "applied") in SORTS else "applied",
         "dir": "asc" if args.get("dir") == "asc" else "desc", "answers": {}}
    for i, q in enumerate(form["questions"]):
        value = args.get("qa%d" % i, "")
        if q["kind"] in ("yesno", "choice") and value in (("Yes", "No") if q["kind"] == "yesno" else q["choices"]):
            f["answers"][q["text"]] = value
    return f


def _query(f: Dict[str, Any], job: Dict[str, Any]) -> str:
    """The filters as a query string, for links that keep them (previous and next, sorting, export)."""
    parts = [(k, f[k]) for k in ("status", "exp", "edu", "q") if f[k]]
    if f["sort"] != "applied" or f["dir"] != "desc":
        parts += [("sort", f["sort"]), ("dir", f["dir"])]
    questions = jobs.form_of(job)["questions"]
    for i, q in enumerate(questions):
        if q["text"] in f["answers"]:
            parts.append(("qa%d" % i, f["answers"][q["text"]]))
    return urlencode(parts)


def _apply_filters(rows: List[Dict[str, Any]], f: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    q = f["q"].lower()
    for r in rows:
        if f["status"] and r["status"] != f["status"]:
            continue
        if f["exp"] and r["experience"] < int(f["exp"]):
            continue
        if f["edu"] and (r["details"] or {}).get("education") != f["edu"]:
            continue
        if any(r["answers_by_q"].get(k) != v for k, v in f["answers"].items()):
            continue
        if q and not any(q in str(x).lower() for x in (r["name"], r["email"], r["phone"], r["number"], r["city"])):
            continue
        out.append(r)
    keys = {"applied": lambda r: r["confirmed_at"], "name": lambda r: r["name"].lower(), "experience": lambda r: r["experience"],
            "salary": lambda r: (r["salary"] is None, r["salary"] or 0), "start": lambda r: START_ORDER.get((r["details"] or {}).get("start"), 99),
            "city": lambda r: r["city"].lower(), "rating": lambda r: r["rating"] or 0,
            "status": lambda r: list(STATUSES).index(r["status"])}
    out.sort(key=keys[f["sort"]], reverse=f["dir"] == "desc")
    return out


def _rows(job: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [row_view(a, job) for a in repo.list_applications(db(), job["id"])]


@bp.get("/dashboard/jobs/<int:number>/applicants")
@login_required
def applicants_page(number: int):
    job = _owner_job(number)
    rows = _rows(job)
    f = _filters(request.args, job)
    shown = _apply_filters(rows, f)
    counts = {key: 0 for key in STATUSES}
    for r in rows:
        counts[r["status"]] += 1
    form = jobs.form_of(job)
    return render_template("app/job_applicants.html", user=current_user(), j=jobs.view(job, 0), rows=shown, total=len(rows),
                           counts=counts, statuses=STATUSES, f=f, query=_query(f, job), sorts=SORTS,
                           questions=[(i, q) for i, q in enumerate(form["questions"]) if q["kind"] in ("yesno", "choice")],
                           education=jobs.EDUCATION, periods=jobs.PERIODS,
                           status_query=lambda s: _query(dict(f, status=s), job),
                           sort_link=lambda key: _query(dict(f, sort=key, dir="asc" if f["sort"] == key and f["dir"] == "desc" else "desc"), job))


@bp.get("/dashboard/jobs/<int:number>/applicants.xlsx")
@login_required
def applicants_spreadsheet(number: int):
    job = _owner_job(number)
    f = _filters(request.args, job)
    rows = _apply_filters(_rows(job), f)
    questions = [q["text"] for q in jobs.form_of(job)["questions"]]
    for r in rows:
        questions += [x["q"] for x in r["answers"] or [] if x["q"] not in questions]
    questions = questions[:5]

    def cells(r):
        d = r["details"] or {}
        history = "; ".join("%s, %s (%s – %s)" % (w["title"], w["company"], w["from"] or "?", w["to"] or "now")
                            for w in d.get("work_history") or [])
        return ((r["number"], r["name"], r["email"], r["phone"], r["city"], r["years"], r["education_label"], history,
                 d.get("skills", ""), d.get("profile_link", ""), "" if r["salary"] is None else str(r["salary"]), r["start_label"],
                 d.get("message", "")) + tuple(r["answers_by_q"].get(q, "") for q in questions)
                + (r["status_label"], str(r["rating"] or ""), r["notes"], r["interview"],
                   r["confirmed_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M"), "Yes" if r["email_checked"] else "No"))
    data = xlsx("Applicants", (("Number", 12), ("Name", 26), ("Email", 30), ("Phone", 18), ("City", 16), ("Experience (years)", 10),
                               ("Education", 20), ("Work history", 40), ("Skills", 30), ("Profile link", 30),
                               ("Expected salary (%s)" % job["currency"], 14), ("Can start", 14), ("Message", 40))
                + tuple((q, 24) for q in questions)
                + (("Status", 14), ("Rating", 8), ("Notes", 40), ("Interview", 24), ("Applied (UTC)", 18), ("Email confirmed", 10)),
                (cells(r) for r in rows))
    resp = Response(data, mimetype=MIME)
    resp.headers["Content-Disposition"] = 'attachment; filename="softcard-applicants-%d.xlsx"' % number
    return resp


@bp.get("/dashboard/jobs/<int:number>/applicants/<int:seq>")
@login_required
def applicant_page(number: int, seq: int):
    job = _owner_job(number)
    a = repo.get_application(db(), job["id"], seq) if 0 < seq < jobs.NUMBER_MAX else None
    if not a:
        abort(404)
    repo.mark_application_seen(db(), a["id"])
    f = _filters(request.args, job)
    order = [r["seq"] for r in _apply_filters(_rows(job), f)]
    at = order.index(seq) if seq in order else -1
    prev_seq = order[at - 1] if at > 0 else None
    next_seq = order[at + 1] if 0 <= at < len(order) - 1 else None
    events = repo.application_events(db(), a["id"])
    v = jobs.view(job, 0)
    iv = interview_view(repo.latest_interview(db(), a["id"]), "")
    defaults = repo.interview_defaults(db(), job["id"]) or {}
    form = {"kind": (iv or defaults).get("kind", "in_person"), "place": (iv or defaults).get("place", ""),
            "link": (iv or defaults).get("link", ""), "note": (iv or defaults).get("note", ""),
            "utc_offset": (iv or defaults).get("utc_offset", job["utc_offset"]),
            "starts": iv["local_value"] if iv and not iv["cancelled_at"] else ""}
    profile = repo.event_profile(db(), job["user_id"], job["profile_id"])
    row = row_view(a, job)
    return render_template("app/job_applicant.html", user=current_user(), j=v, a=row, statuses=STATUSES,
                           events=[dict(e, label=STATUSES.get(e["status"], ("", ""))[0], when=jobs.day_text(e["created_at"], job["utc_offset"]))
                                   for e in events],
                           query=_query(f, job), prev_seq=prev_seq, next_seq=next_seq, position=at + 1, count=len(order),
                           document=document_data(job, v, a, ""), interview=iv, form=form, kinds=INTERVIEW_KINDS,
                           responses=RESPONSES, offsets=OFFSETS,
                           messages=messages(job, v, row, iv, jobs.contact_view(job, profile, False),
                                             track_url(track_code(a["id"], a["resends"]))),
                           open_update=request.args.get("update", ""))


def _changes(body: Dict[str, Any]) -> Dict[str, Any]:
    changes: Dict[str, Any] = {}
    if "status" in body:
        if body["status"] not in STATUSES or body["status"] == "withdrawn":
            raise ValidationError("Choose a status.", "status")
        changes["status"] = body["status"]
    if "rating" in body:
        rating = body["rating"]
        if rating is not None and (not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 5):
            raise ValidationError("A rating is from 1 to 5 stars.", "rating")
        changes["rating"] = rating
    if "notes" in body:
        changes["notes"] = validate_multiline("notes", "Your notes", body.get("notes"), NOTES_LIMIT)
    return changes


@bp.put("/api/jobs/<int:number>/applicants/<int:seq>")
@api_login_required
def api_update_applicant(number: int, seq: int):
    user = current_user()
    job = repo.get_own_job(db(), user["id"], number) if 0 < number < jobs.NUMBER_MAX else None
    body = _body()
    if not job or body is None:
        return api_error("This applicant does not exist.", 404)
    try:
        changes = _changes(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    a = repo.update_application(db(), job["id"], seq, changes)
    if not a:
        return api_error("This applicant does not exist.", 404)
    return jsonify(status=a["status"], status_label=STATUSES[a["status"]][0], rating=a["rating"])


def _own_job_api(number: int) -> Optional[Dict[str, Any]]:
    user = current_user()
    return repo.get_own_job(db(), user["id"], number) if 0 < number < jobs.NUMBER_MAX else None


def validate_interview(body: Dict[str, Any]) -> Dict[str, Any]:
    offset = body.get("utc_offset")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset not in OFFSETS:
        raise ValidationError("Choose the time zone.", "utc_offset")
    starts = jobs._parse_local(body.get("starts_at"), offset, "starts_at", "The interview date and time")
    if starts <= datetime.now(timezone.utc):
        raise ValidationError("The interview time is in the past.", "starts_at")
    if starts > datetime.now(timezone.utc) + timedelta(days=366):
        raise ValidationError("The interview can be at most a year from now.", "starts_at")
    kind = body.get("kind")
    if kind not in INTERVIEW_KINDS:
        raise ValidationError("Choose the type of interview.", "kind")
    d = {"starts_at": starts, "utc_offset": offset, "kind": kind,
         "place": check_text("place", "The place", normalize_text(body.get("place")), PLACE_LIMIT, kind == "in_person"),
         "link": validate_url("link", "The link", normalize_text(body.get("link"))) if kind == "video" else "",
         "note": validate_multiline("note", "The note", body.get("note"), INTERVIEW_NOTE_LIMIT)}
    if kind == "video" and not d["link"]:
        raise ValidationError("The link to the video call is required.", "link")
    if kind == "video":
        d["place"] = ""
    return d


@bp.put("/api/jobs/<int:number>/applicants/<int:seq>/interview")
@api_login_required
def api_save_interview(number: int, seq: int):
    job, body = _own_job_api(number), _body()
    if not job or body is None:
        return api_error("This applicant does not exist.", 404)
    try:
        d = validate_interview(body)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    a = repo.get_application(db(), job["id"], seq) if 0 < seq < jobs.NUMBER_MAX else None
    if not a:
        return api_error("This applicant does not exist.", 404)
    clashes = repo.interview_clashes(db(), job["id"], d["starts_at"], a["id"], CLASH_MINUTES)
    if clashes and not body.get("clash_ok"):
        return jsonify(error="%s already %s an interview at about this time." % (_names(clashes), "has" if len(clashes) == 1 else "have"),
                       clash=clashes), 409
    result = repo.save_interview(db(), job["id"], seq, d, _interview_words(d))
    if result == "withdrawn":
        return api_error("The applicant withdrew this application.", 409)
    if not result:
        return api_error("This applicant does not exist.", 404)
    return jsonify(saved=result[2], message="invitation" if result[2] == "new" else "changed")


@bp.delete("/api/jobs/<int:number>/applicants/<int:seq>/interview")
@api_login_required
def api_cancel_interview(number: int, seq: int):
    job = _own_job_api(number)
    if not job or not repo.cancel_interview(db(), job["id"], seq):
        return api_error("There is no interview to cancel.", 404)
    return jsonify(cancelled=True, message="cancelled")


@bp.post("/api/jobs/<int:number>/applicants/<int:seq>/message")
@api_login_required
def api_log_message(number: int, seq: int):
    job, body = _own_job_api(number), _body() or {}
    kind, via = body.get("type"), body.get("via")
    if kind not in MESSAGE_LABELS or via not in MESSAGE_VIA:
        return api_error("Invalid request.", 400)
    if not job or not repo.log_application_message(db(), job["id"], seq, "%s (%s)" % (MESSAGE_LABELS[kind], MESSAGE_VIA[via])):
        return api_error("This applicant does not exist.", 404)
    return jsonify(logged=True)


@bp.put("/api/jobs/<int:number>/applicants")
@api_login_required
def api_update_many(number: int):
    user = current_user()
    job = repo.get_own_job(db(), user["id"], number) if 0 < number < jobs.NUMBER_MAX else None
    body = _body() or {}
    if not job:
        return api_error("This job does not exist.", 404)
    seqs = body.get("seqs")
    if not isinstance(seqs, list) or not seqs or len(seqs) > KEPT_MAX or not all(isinstance(s, int) and not isinstance(s, bool) for s in seqs):
        return api_error("Choose the applicants first.", 400)
    if body.get("status") not in STATUSES or body["status"] == "withdrawn":
        return api_error("Choose a status.", 400, "status")
    changed = repo.set_applications_status(db(), job["id"], seqs, body["status"])
    return jsonify(changed=changed)


@bp.delete("/api/jobs/<int:number>/applicants/<int:seq>")
@api_login_required
def api_delete_applicant(number: int, seq: int):
    user = current_user()
    job = repo.get_own_job(db(), user["id"], number) if 0 < number < jobs.NUMBER_MAX else None
    if not job or not repo.delete_application(db(), job["id"], seq):
        return api_error("This applicant does not exist.", 404)
    current_app.logger.info("user %s deleted application %s-%s", user["id"], number, seq)
    return jsonify(deleted=True)


# ------------------------------------------------------------ background

def forget_old() -> None:
    unconfirmed, old = repo.forget_job_applications(db(), KEEP_DAYS)
    if unconfirmed or old:
        current_app.logger.info("deleted %d unconfirmed and %d old job applications", unconfirmed, old)


def start(app: Flask) -> None:
    """Delete unconfirmed and old applications every hour."""
    def loop() -> None:
        while not stop.wait(CLEANUP_EVERY):
            try:
                with app.app_context():
                    forget_old()
            except Exception:
                app.logger.exception("could not delete old job applications")

    stop = threading.Event()
    threading.Thread(target=loop, name="job-applications", daemon=True).start()
