"""Jobs: an account posts a job vacancy, shares it anywhere, and people apply without an account.

  GET    /dashboard/jobs                        the owner's jobs
  GET    /dashboard/jobs/new                    form for a new job
  GET    /dashboard/jobs/<number>               one job: status, link, QR code, applicants
  GET    /dashboard/jobs/<number>/edit          form to change it (job_edits times once published)
  GET    /dashboard/jobs/<number>/logo.png      its logo, also for drafts (the owner's own preview)
  POST   /api/jobs                              create a draft {see validate_job; publish: true publishes at once}
  PUT    /api/jobs/<number>                     change the details (same fields; remove_logo)
  POST   /api/jobs/<number>/publish             draft, paused or closed -> open (the first time costs credits on Basic)
  PUT    /api/jobs/<number>/status              {status: paused | closed}
  DELETE /api/jobs/<number>                     delete the job and its applications
  GET    /jobs/<words>-<number>                 the job page (other words redirect to the current address)
  GET    /job-logo/<number>.png                 the logo on the job page
  POST   /api/jobs/<number>/report              "Report this job" {reason, details}

Plans: on Basic, publishing a job costs a credit the first time (usage.py), and
its last date to apply must fall within the days a Basic job stays live after it
was published; a draft is free. Premium has no limit. A published job's details
can be changed job_edits times; drafts can be changed freely.

A job is open until its last date to apply (or, on Basic, until it stops being
live): then it shows as closed by itself. A paused or closed job page stays
online and says so.
"""

import hashlib
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request

from . import repo, usage
from .auth import api_error, api_login_required, client_ip, current_user, db, limited, login_required
from .countries import COUNTRIES, CURRENCIES, CURRENCY_OF
from .photo import process_logo
from .validation import (ValidationError, check_text, normalize_text, validate_email, validate_multiline, validate_phone,
                         validate_url)

bp = Blueprint("jobs", __name__)

JOB_TYPES = {"full_time": "Full-time", "part_time": "Part-time", "contract": "Contract", "internship": "Internship",
             "temporary": "Temporary"}
WORKPLACES = {"on_site": "On-site", "hybrid": "Hybrid", "remote": "Remote"}
EDUCATION = {"": "Not required", "secondary": "Secondary school", "higher_secondary": "Higher secondary (A levels or similar)",
             "diploma": "Diploma", "bachelor": "Bachelor's degree", "master": "Master's degree", "doctorate": "Doctorate"}
SALARY_KINDS = {"range": "Range", "fixed": "Fixed amount", "negotiable": "Negotiable"}
PERIODS = {"month": "a month", "year": "a year", "week": "a week", "day": "a day", "hour": "an hour"}
PERIOD_NAMES = {"month": "Per month", "year": "Per year", "week": "Per week", "day": "Per day", "hour": "Per hour"}
EXPERIENCE_CHOICES = (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20)
CONTACT_KEYS = ("name", "email", "phone", "whatsapp", "profile")
REPORT_REASONS = {"money": "It asks for money", "fake": "Fake job or no real company", "not_job": "Not a job, or an advert",
                  "duplicate": "A copy of another job", "offensive": "Offensive or discriminating", "other": "Something else"}
# The application form: fields besides the ones always asked (name, email, phone, city, experience).
FORM_FIELDS = {"education": "Highest education", "work_history": "Work history (up to 3 jobs)", "skills": "Skills",
               "profile_link": "Profile link (LinkedIn, Softcard, portfolio or an online CV)",
               "expected_salary": "Expected salary", "start": "Can start from", "message": "Short message"}
FIELD_MODES = {"required": "Required", "optional": "Optional", "hidden": "Hidden"}
DEFAULT_FIELDS = {"education": "optional", "work_history": "hidden", "skills": "optional", "profile_link": "optional",
                  "expected_salary": "optional", "start": "optional", "message": "optional"}
QUESTION_KINDS = {"yesno": "Yes or no", "choice": "Choice", "number": "Number", "text": "Short text"}
QUESTIONS_MAX, QUESTION_LIMIT, CHOICES_MAX, CHOICE_LIMIT = 5, 150, 10, 60
START_CHOICES = {"now": "Now", "2_weeks": "In 2 weeks", "1_month": "In 1 month", "2_months": "In 2 months or more"}
STATES = {"draft": ("", "Draft"), "open": ("badge-ok", "Open"), "paused": ("badge-warn", "Paused"),
          "closed": ("", "Closed"), "ended": ("", "Closed: last date passed")}

TITLE_LIMIT, COMPANY_LIMIT, ABOUT_LIMIT, CITY_LIMIT = 120, 100, 1000, 80
DUTIES_LIMIT, BENEFITS_LIMIT, HOURS_LIMIT, NAME_LIMIT, DETAILS_LIMIT = 4000, 2000, 200, 80, 1000
VACANCIES_MAX, SALARY_MAX, EXPERIENCE_MAX, REMOTE_FROM_MAX = 1000, 10 ** 12, 40, 30
NUMBER_MAX = 2_000_000_000
LOCAL_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$")
PATH_RE = re.compile(r"^(?:[a-z0-9]+(?:-[a-z0-9]+)*-)?(\d{1,10})$")
SLUG_RE = re.compile(r"^[a-z0-9]{8}$")
CSP_JOB = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
           "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def base_url() -> str:
    return current_app.config["PUBLIC_BASE_URL"].rstrip("/") or request.host_url.rstrip("/")


# ------------------------------------------------------------- addresses

def words(j: Dict[str, Any]) -> str:
    """"office-assistant-your-company-dhaka": the readable part of the job's address (ASCII only)."""
    parts = [j["title"], j["company"], j["city"] if j["workplace"] != "remote" else "remote"]
    text = unicodedata.normalize("NFKD", " ".join(p for p in parts if p)).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:80].rstrip("-") or "job"


def urls(j: Dict[str, Any]) -> Dict[str, str]:
    n = j["number"]
    path = "/jobs/%s-%d" % (words(j), n)
    stamp = int(j["updated_at"].timestamp())
    return {"path": path, "link": base_url() + path, "page": "/dashboard/jobs/%d" % n, "edit": "/dashboard/jobs/%d/edit" % n,
            "logo": ("/job-logo/%d.png?v=%d" % (n, stamp)) if j.get("has_logo") else "",
            "own_logo": ("/dashboard/jobs/%d/logo.png?v=%d" % (n, stamp)) if j.get("has_logo") else ""}


# ----------------------------------------------------------------- texts

def _local(value: Optional[datetime], offset: int) -> Optional[datetime]:
    return value.astimezone(timezone(timedelta(minutes=offset))) if value else None


def _offset_label(minutes: int) -> str:
    h, m = divmod(abs(minutes), 60)
    return "GMT%s%d%s" % ("+" if minutes >= 0 else "-", h, ":%02d" % m if m else "")


def day_text(value: Optional[datetime], offset: int, time: bool = True) -> str:
    """"Tue 30 Dec 2026, 17:00 (GMT+6)" in the owner's time."""
    local = _local(value, offset)
    if not local:
        return ""
    text = "%s %d %s" % (local.strftime("%a"), local.day, local.strftime("%b %Y"))
    return "%s, %s (%s)" % (text, local.strftime("%H:%M"), _offset_label(offset)) if time else text


def _amount(n: int) -> str:
    return "{:,}".format(n)


def salary_text(j: Dict[str, Any]) -> str:
    if j["salary_kind"] == "negotiable":
        return "Negotiable"
    amount = _amount(j["salary_min"]) if j["salary_kind"] == "fixed" else "%s – %s" % (_amount(j["salary_min"]), _amount(j["salary_max"]))
    return "%s %s %s" % (j["currency"], amount, PERIODS.get(j["salary_period"], ""))


def experience_text(years: Optional[int]) -> str:
    if years is None:
        return ""
    return "Freshers welcome" if years == 0 else "At least %d year%s" % (years, "" if years == 1 else "s")


def country_name(code: str) -> str:
    return COUNTRIES.get(code, "")


def location_text(j: Dict[str, Any]) -> str:
    """"Dhaka, Bangladesh", "Dhaka, Bangladesh (hybrid)" or "Remote: from Bangladesh, India"."""
    if j["workplace"] == "remote":
        where = ", ".join(country_name(c) for c in j["remote_from"] if country_name(c))
        return "Remote: from " + where if where else "Remote: from anywhere"
    place = ", ".join(x for x in (j["city"], country_name(j["country"])) if x)
    return place + (" (hybrid)" if j["workplace"] == "hybrid" else "")


def text_blocks(text: str) -> List[Dict[str, Any]]:
    """Duties, requirements and benefits: paragraphs, and lines starting with -, *, • or 1. as simple lists.
    The template escapes the text."""
    out: List[Dict[str, Any]] = []
    for para in re.split(r"\n\s*\n", text or ""):
        for line in para.split("\n"):
            line = line.strip()
            if not line:
                continue
            item = re.match(r"^(?:[-*•–]|\d{1,2}[.)])\s+(.+)$", line)
            if item:
                if not out or "list" not in out[-1] or out[-1].get("closed"):
                    out.append({"list": []})
                out[-1]["list"].append(item.group(1))
            else:
                if out and "text" in out[-1] and not out[-1].get("closed"):
                    out[-1]["text"] += "\n" + line
                else:
                    out.append({"text": line})
        if out:
            out[-1]["closed"] = True
    return out


# ------------------------------------------------------------- the state

def ends_at(j: Dict[str, Any]) -> datetime:
    """When applying closes by itself: the last date, or earlier when a Basic job stops being live."""
    return min(j["apply_until"], j["live_until"]) if j.get("live_until") else j["apply_until"]


def state(j: Dict[str, Any], now: Optional[datetime] = None) -> str:
    """draft, open, paused, closed (by the owner) or ended (the last date passed)."""
    now = now or datetime.now(timezone.utc)
    if j["status"] == "open" and ends_at(j) <= now:
        return "ended"
    return j["status"]


def view(j: Dict[str, Any], edit_limit: int) -> Dict[str, Any]:
    """What the pages show for one job."""
    s = state(j)
    contact = j["contact"] or {}
    return dict(j, **urls(j), state=s, state_class=STATES[s][0], state_label=STATES[s][1],
                type_label=JOB_TYPES.get(j["job_type"], ""), workplace_label=WORKPLACES.get(j["workplace"], ""),
                location=location_text(j), salary=salary_text(j), experience_label=experience_text(j["experience"]),
                education_label=EDUCATION.get(j["education"], "") if j["education"] else "",
                until_text=day_text(j["apply_until"], j["utc_offset"]),
                until_day=day_text(j["apply_until"], j["utc_offset"], False),
                posted_day=day_text(j["published_at"], j["utc_offset"], False),
                live_text=usage.until_text(j.get("live_until"), j["utc_offset"]),
                edits_left=max(0, edit_limit - j["edits"]) if j["published_at"] else None,
                duties_blocks=text_blocks(j["duties"]), requirements_blocks=text_blocks(j["requirements"]),
                benefits_blocks=text_blocks(j["benefits"]), contact=contact)


def contact_view(j: Dict[str, Any], profile: Optional[Dict[str, Any]], public: bool) -> Dict[str, Any]:
    """The contact details with links; on the job page only the ones the owner chose to show."""
    c = j["contact"] or {}
    show = c.get("show") or {}
    keep = (lambda key: bool(show.get(key))) if public else (lambda key: True)
    out = {"name": c.get("name", "") if keep("name") else "", "title": c.get("title", "") if keep("name") else "",
           "email": c.get("email", "") if keep("email") else "", "phone": c.get("phone", "") if keep("phone") else "",
           "whatsapp": c.get("whatsapp", "") if keep("whatsapp") else "", "profile": None}
    out["tel"] = re.sub(r"[^0-9+]", "", out["phone"])
    out["wa"] = "https://wa.me/" + re.sub(r"[^0-9]", "", out["whatsapp"]) if out["whatsapp"] else ""
    if profile and keep("profile"):
        from .profiles import urls as profile_urls
        link = profile_urls(profile)["link"]
        out["profile"] = {"link": link, "handle": link.rsplit("/p/", 1)[-1]}
    out["any"] = bool(out["name"] or out["email"] or out["phone"] or out["whatsapp"] or out["profile"])
    return out


def quota(user: Dict[str, Any]) -> Dict[str, Any]:
    return usage.for_new(user, "job")


# ------------------------------------------------------------ validation

def _parse_local(value: Any, offset: int, field: str = "apply_until", label: str = "The last date to apply") -> datetime:
    text = normalize_text(value)
    if not text:
        raise ValidationError("%s is required." % label, field)
    match = LOCAL_RE.match(text)
    try:
        if not match:
            raise ValueError
        local = datetime(*(int(g) for g in match.groups()), tzinfo=timezone(timedelta(minutes=offset)))
    except ValueError:
        raise ValidationError("%s is not a valid date and time." % label, field)
    return local.astimezone(timezone.utc)


def _whole(value: Any, field: str, message: str, low: int, high: int, required: bool) -> Optional[int]:
    if value in (None, ""):
        if required:
            raise ValidationError(message, field)
        return None
    if isinstance(value, str) and value.strip().isdecimal():
        value = int(value.strip())
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise ValidationError(message, field)
    return value


def validate_job(body: Dict[str, Any], old: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The job's details from the form. old: the saved job, when changing one."""
    offset = body.get("utc_offset")
    if not isinstance(offset, int) or isinstance(offset, bool) or not -840 <= offset <= 840:
        raise ValidationError("The time zone is missing. Reload the page, then try again.", "apply_until")
    d: Dict[str, Any] = {
        "title": check_text("title", "The job title", normalize_text(body.get("title")), TITLE_LIMIT, True),
        "company": check_text("company", "The company name", normalize_text(body.get("company")), COMPANY_LIMIT, True),
        "company_site": validate_url("company_site", "The website", normalize_text(body.get("company_site"))),
        "company_about": validate_multiline("company_about", "About the company", body.get("company_about"), ABOUT_LIMIT),
        "utc_offset": offset,
    }
    job_type, workplace = body.get("job_type"), body.get("workplace")
    if job_type not in JOB_TYPES:
        raise ValidationError("Choose the job type.", "job_type")
    if workplace not in WORKPLACES:
        raise ValidationError("Choose where the work is done: on-site, hybrid or remote.", "workplace")
    d["job_type"], d["workplace"] = job_type, workplace
    remote = workplace == "remote"
    d["city"] = check_text("city", "The city", normalize_text(body.get("city")), CITY_LIMIT, not remote)
    country = body.get("country") or ""
    if country and country not in COUNTRIES:
        raise ValidationError("Choose a country from the list.", "country")
    if not country and not remote:
        raise ValidationError("The country is required.", "country")
    d["country"] = country
    remote_from = body.get("remote_from") if isinstance(body.get("remote_from"), list) else []
    if not remote:
        remote_from = []
    if len(remote_from) > REMOTE_FROM_MAX or any(c not in COUNTRIES for c in remote_from):
        raise ValidationError("Choose up to %d countries from the list." % REMOTE_FROM_MAX, "remote_from")
    d["remote_from"] = sorted(set(remote_from), key=lambda c: COUNTRIES[c])
    d["vacancies"] = _whole(body.get("vacancies"), "vacancies", "The number of vacancies must be from 1 to %s."
                            % _amount(VACANCIES_MAX), 1, VACANCIES_MAX, False) or 1

    kind = body.get("salary_kind")
    if kind not in SALARY_KINDS:
        raise ValidationError("Choose a salary range, a fixed amount or “Negotiable”.", "salary_kind")
    if body.get("currency") not in CURRENCIES:
        raise ValidationError("Choose the currency.", "currency")
    if body.get("salary_period") not in PERIODS:
        raise ValidationError("Choose how often the salary is paid.", "salary_period")
    d.update(salary_kind=kind, currency=body["currency"], salary_period=body["salary_period"], salary_min=None, salary_max=None)
    if kind in ("range", "fixed"):
        what = "The amount" if kind == "fixed" else "The lowest salary"
        d["salary_min"] = _whole(body.get("salary_min"), "salary_min", "%s must be a whole number above 0." % what,
                                 1, SALARY_MAX, True)
    if kind == "range":
        d["salary_max"] = _whole(body.get("salary_max"), "salary_max", "The highest salary must be a whole number above 0.",
                                 1, SALARY_MAX, True)
        if d["salary_max"] <= d["salary_min"]:
            raise ValidationError("The highest salary must be more than the lowest.", "salary_max")

    d["experience"] = _whole(body.get("experience"), "experience", "Choose the minimum experience.", 0, EXPERIENCE_MAX, False)
    education = body.get("education") or ""
    if education not in EDUCATION:
        raise ValidationError("Choose the education from the list.", "education")
    d["education"] = education
    d["duties"] = validate_multiline("duties", "The duties", body.get("duties"), DUTIES_LIMIT, True)
    d["requirements"] = validate_multiline("requirements", "The requirements and skills", body.get("requirements"),
                                           DUTIES_LIMIT, True)
    d["benefits"] = validate_multiline("benefits", "The benefits", body.get("benefits"), BENEFITS_LIMIT)
    d["hours"] = check_text("hours", "The working hours", normalize_text(body.get("hours")), HOURS_LIMIT, False)

    d["apply_until"] = _parse_local(body.get("apply_until"), offset)
    changed = not old or abs((old["apply_until"] - d["apply_until"]).total_seconds()) >= 60
    if changed and d["apply_until"] <= datetime.now(timezone.utc):
        raise ValidationError("The last date to apply is in the past.", "apply_until")

    c = body.get("contact") if isinstance(body.get("contact"), dict) else {}
    show = c.get("show") if isinstance(c.get("show"), dict) else {}
    contact = {
        "name": check_text("contact_name", "The contact person", normalize_text(c.get("name")), NAME_LIMIT, True),
        "title": check_text("contact_title", "The contact person's job title", normalize_text(c.get("title")), NAME_LIMIT, False),
        "email": validate_email("contact_email", "The contact email", normalize_text(c.get("email"))),
        "phone": validate_phone("contact_phone", "The phone number", normalize_text(c.get("phone")), False),
        "whatsapp": validate_phone("contact_whatsapp", "The WhatsApp number", normalize_text(c.get("whatsapp")), False),
    }
    if not contact["email"]:
        raise ValidationError("The contact email is required: it is in your messages to applicants.", "contact_email")
    if c.get("whatsapp_same") is True:
        contact["whatsapp"] = contact["phone"]
    for key in ("phone", "whatsapp"):
        if contact[key] and len(re.sub(r"[^0-9]", "", contact[key])) < 7:
            raise ValidationError("Enter the number with its country code, for example +880 1711-000000.", "contact_" + key)
    contact = {k: v for k, v in contact.items() if v}
    contact["whatsapp_same"] = c.get("whatsapp_same") is True and bool(contact.get("phone"))
    contact["show"] = {key: show.get(key, key == "name") is True for key in CONTACT_KEYS}
    d["contact"] = contact
    d["form"] = validate_form(body.get("form")) if "form" in body else (old["form"] if old else form_of({"form": {}}))
    listed = body.get("listed")
    d["listed"] = listed if isinstance(listed, bool) else (old["listed"] if old else True)
    return d


def form_of(j: Dict[str, Any]) -> Dict[str, Any]:
    """The job's application form, with the default for any field not set."""
    f = j.get("form") or {}
    return {"fields": dict(DEFAULT_FIELDS, **{k: v for k, v in (f.get("fields") or {}).items() if k in FORM_FIELDS}),
            "questions": f.get("questions") or []}


def validate_form(value: Any) -> Dict[str, Any]:
    value = value if isinstance(value, dict) else {}
    raw = value.get("fields") if isinstance(value.get("fields"), dict) else {}
    fields = {}
    for key in FORM_FIELDS:
        mode = raw.get(key, DEFAULT_FIELDS[key])
        if mode not in FIELD_MODES:
            raise ValidationError("Choose required, optional or hidden for each field.", "field_" + key)
        fields[key] = mode
    items = value.get("questions") if isinstance(value.get("questions"), list) else []
    if len(items) > QUESTIONS_MAX:
        raise ValidationError("You can add up to %d questions." % QUESTIONS_MAX, "questions")
    questions = []
    for i, q in enumerate(items):
        q = q if isinstance(q, dict) else {}
        text = check_text("question_%d" % i, "The question", normalize_text(q.get("text")), QUESTION_LIMIT, False)
        if not text:
            continue
        kind = q.get("kind")
        if kind not in QUESTION_KINDS:
            raise ValidationError("Choose the type of answer.", "question_%d" % i)
        choices: List[str] = []
        if kind == "choice":
            raw_choices = q.get("choices") if isinstance(q.get("choices"), list) else []
            for c in raw_choices:
                c = check_text("question_%d" % i, "A choice", normalize_text(c), CHOICE_LIMIT, False)
                if c and c.lower() not in (x.lower() for x in choices):
                    choices.append(c)
            if not 2 <= len(choices) <= CHOICES_MAX:
                raise ValidationError("A choice question needs 2 to %d choices, one per line." % CHOICES_MAX, "question_%d" % i)
        questions.append({"text": text, "kind": kind, "choices": choices, "required": q.get("required") is True})
    if len({q["text"].lower() for q in questions}) < len(questions):
        raise ValidationError("Two questions are the same.", "questions")
    return {"fields": fields, "questions": questions}


def _profile_id(user: Dict[str, Any], body: Dict[str, Any]) -> Optional[int]:
    slug = body.get("profile")
    if slug in (None, ""):
        return None
    row = repo.get_own_profile(db(), user["id"], slug) if isinstance(slug, str) and SLUG_RE.match(slug) else None
    if not row:
        raise ValidationError("Choose one of your profiles.", "profile")
    return row["id"]


def _logo(body: Dict[str, Any], creating: bool) -> Any:
    if body.get("logo"):
        return process_logo(body["logo"], "logo", 600, 250_000, "The logo")
    if creating:
        return None
    return None if body.get("remove_logo") is True else repo.KEEP_PHOTO


def check_live(user: Dict[str, Any], apply_until: datetime, live_until: Optional[datetime], offset: int) -> None:
    """On Basic, the last date must fall within the days a job stays live (from publishing; for a draft, from now)."""
    if user["plan_info"]["premium"]:
        return
    until = live_until or usage.live_until(user, "job")
    if apply_until > until:
        raise ValidationError("On Basic, a job stays live for %d days after it is published: pick a last date to apply up "
                              "to %s. Premium has no limit." % (usage.limits()["job_days"], usage.until_text(until, offset)),
                              "apply_until")


# ------------------------------------------------------------- the owner

def _own(user: Dict[str, Any], number: int) -> Optional[Dict[str, Any]]:
    return repo.get_own_job(db(), user["id"], number) if 0 < number < NUMBER_MAX else None


@bp.get("/dashboard/jobs")
@login_required
def jobs_page():
    user = current_user()
    limit = user["plan_info"]["job_edits"]
    items = [view(j, limit) for j in repo.list_jobs(db(), user["id"])]
    return render_template("app/jobs.html", user=user, items=items, quota=quota(user), edit_limit=limit,
                           created=request.args.get("created", ""))


def _form(user: Dict[str, Any], j: Optional[Dict[str, Any]]):
    limit = user["plan_info"]["job_edits"]
    form = None
    if j:
        local = _local(j["apply_until"], j["utc_offset"])
        form = dict(view(j, limit), apply_value=local.strftime("%Y-%m-%dT%H:%M"))
    profiles = [{"slug": p["slug"], "label": p["data"].get("name") or p["label"], "id": p["id"],
                 "org": p["data"].get("org") or p["data"].get("company") or ""}
                for p in repo.list_profiles(db(), user["id"])]
    return render_template("app/job_edit.html", user=user, job=form, quota=quota(user), edit_limit=limit, profiles=profiles,
                           job_types=JOB_TYPES, workplaces=WORKPLACES, education=EDUCATION, salary_kinds=SALARY_KINDS,
                           periods=PERIOD_NAMES, experience=EXPERIENCE_CHOICES, countries=COUNTRIES, currencies=CURRENCIES,
                           currency_of=CURRENCY_OF, company=next((p["org"] for p in profiles if p["org"]), ""),
                           limits={"title": TITLE_LIMIT, "company": COMPANY_LIMIT, "about": ABOUT_LIMIT, "city": CITY_LIMIT,
                                   "duties": DUTIES_LIMIT, "benefits": BENEFITS_LIMIT, "hours": HOURS_LIMIT, "name": NAME_LIMIT,
                                   "vacancies": VACANCIES_MAX, "remote_from": REMOTE_FROM_MAX, "question": QUESTION_LIMIT},
                           form_fields=FORM_FIELDS, field_modes=FIELD_MODES, question_kinds=QUESTION_KINDS,
                           questions_max=QUESTIONS_MAX, app_form=form_of(j) if j else form_of({"form": {}}))


@bp.get("/dashboard/jobs/new")
@login_required
def new_job():
    return _form(current_user(), None)


@bp.get("/dashboard/jobs/<int:number>/edit")
@login_required
def edit_job(number: int):
    user = current_user()
    j = _own(user, number)
    if not j:
        abort(404)
    return _form(user, j)


@bp.get("/dashboard/jobs/<int:number>")
@login_required
def job_page(number: int):
    user = current_user()
    j = _own(user, number)
    if not j:
        abort(404)
    v = view(j, user["plan_info"]["job_edits"])
    profile = repo.event_profile(db(), user["id"], j["profile_id"])
    return render_template("app/job.html", user=user, j=v, quota=quota(user), contact=contact_view(j, profile, False),
                           saved=request.args.get("saved") == "1", share=share_data(v, contact_view(j, profile, True)))


def _lines(blocks: List[Dict[str, Any]], most: int) -> List[str]:
    out: List[str] = []
    for b in blocks:
        out += b["list"] if "list" in b else b["text"].split("\n")
    return out[:most]


def share_data(v: Dict[str, Any], contact: Dict[str, Any]) -> Dict[str, Any]:
    """The ready post, and what job-share.js draws on the square picture and the flyer."""
    short = "%s/j/%d" % (base_url(), v["number"])
    facts = [("Location", v["location"]), ("Job type", "%s · %s" % (v["type_label"], v["workplace_label"])), ("Salary", v["salary"])]
    lines = ["We're hiring: %s" % v["title"], "%s · %s" % (v["company"], v["location"]),
             "%s · %s" % (v["type_label"], v["workplace_label"]), "Salary: %s" % v["salary"]]
    if v.get("vacancies") and v["vacancies"] > 1:
        lines.append("Vacancies: %d" % v["vacancies"])
    lines += ["Apply by %s" % v["until_day"], "", "Apply here: %s" % v["link"]]
    post = "\n".join(lines)
    reach = [x for x in (contact["email"], contact["phone"], ("WhatsApp " + contact["whatsapp"]) if contact["whatsapp"] else "") if x]
    return {"title": v["title"], "company": v["company"], "logo": v["own_logo"], "link": v["link"], "short": short,
            "short_text": short.split("://", 1)[-1], "number": v["number"], "post": post,
            "facts": facts, "until": v["until_day"],
            "more": [x for x in (("Experience", v["experience_label"]), ("Education", v["education_label"]),
                                 ("Vacancies", str(v["vacancies"]) if v.get("vacancies") else "")) if x[1]],
            "duties": _lines(v["duties_blocks"], 6), "requirements": _lines(v["requirements_blocks"], 6),
            "contact": ", ".join(x for x in (contact["name"], contact["title"]) if x), "reach": "  ·  ".join(reach),
            "file": "job-%d" % v["number"]}


@bp.put("/api/jobs/<int:number>/listed")
@api_login_required
def api_listed(number: int):
    body = request.get_json(silent=True) or {}
    if not isinstance(body.get("listed"), bool):
        return api_error("Invalid request.", 400)
    if not (0 < number < NUMBER_MAX and repo.set_job_listed(db(), current_user()["id"], number, body["listed"])):
        return api_error("This job does not exist.", 404)
    return jsonify(listed=body["listed"])


@bp.get("/j/<int:number>")
def short_link(number: int):
    """The short link printed on pictures and flyers."""
    j = repo.get_public_job(db(), number) if 0 < number < NUMBER_MAX else None
    if not j or j["status"] == "draft":
        abort(404)
    return redirect(urls(j)["path"], 301)


@bp.get("/dashboard/jobs/<int:number>/logo.png")
@login_required
def own_logo(number: int):
    row = repo.get_own_job_logo(db(), current_user()["id"], number) if 0 < number < NUMBER_MAX else None
    if not row:
        abort(404)
    resp = Response(bytes(row["logo"]), mimetype="image/png")
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable" if request.args.get("v") else "private, no-cache"
    return resp


def _body() -> Optional[Dict[str, Any]]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


def _publish(user: Dict[str, Any], j: Dict[str, Any]):
    """Open a job: (row, None) or (None, error response)."""
    if j["published_at"] is None or j["status"] in ("closed", "paused") or state(j) == "ended":
        try:
            if j["apply_until"] <= datetime.now(timezone.utc):
                raise ValidationError("The last date to apply has passed. Change it before opening the job again.", "apply_until")
            check_live(user, j["apply_until"], j["live_until"], j["utc_offset"])
        except ValidationError as exc:
            return None, api_error(exc.message, 400, exc.field)
    if j["live_until"] and j["live_until"] <= datetime.now(timezone.utc):
        return None, api_error("This job's time on Basic has ended, so it can't be opened again. Post a new job, or "
                               "upgrade to Premium for no limit.", 409)
    first = j["published_at"] is None
    try:
        row = repo.publish_job(db(), user["id"], j["number"], usage.cost(user, "job") if first else None, usage.free_credits(),
                               usage.live_until(user, "job") if first else j["live_until"])
    except repo.QuotaReached:
        return None, api_error("You have no credits left to publish a job. Buy credits, or upgrade to Premium to post "
                               "as many jobs as you like.", 403)
    if first:
        current_app.logger.info("user %s published job %s", user["id"], j["number"])
    return row, None


@bp.post("/api/jobs")
@api_login_required
def api_create():
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    try:
        d = validate_job(body)
        if body.get("publish") is True:
            check_live(user, d["apply_until"], None, d["utc_offset"])
        d["profile_id"] = _profile_id(user, body)
        logo = _logo(body, True)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    j = repo.create_job(db(), user["id"], d, logo)
    if j == "drafts":
        return api_error("You have %d drafts, which is the most. Publish or delete one first." % repo.DRAFTS_MAX, 409)
    current_app.logger.info("user %s created job %s", user["id"], j["number"])
    out = {"number": j["number"], "page": urls(j)["page"], "published": False}
    if body.get("publish") is True:
        row, problem = _publish(user, j)
        if problem:
            out["error"] = problem[0].get_json()["error"]        # the draft is saved; say why it isn't published
            return jsonify(out), 201
        out["published"] = True
    return jsonify(out), 201


@bp.put("/api/jobs/<int:number>")
@api_login_required
def api_update(number: int):
    user = current_user()
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    old = _own(user, number)
    if not old:
        return api_error("This job does not exist.", 404)
    try:
        d = validate_job(body, old)
        if old["published_at"] and state(old) in ("open", "paused"):
            check_live(user, d["apply_until"], old["live_until"], d["utc_offset"])
        d["profile_id"] = _profile_id(user, body)
        logo = _logo(body, False)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    limit = user["plan_info"]["job_edits"]
    j = repo.update_job(db(), user["id"], number, limit, d, logo)
    if j is None:
        return api_error("This job does not exist.", 404)
    if j == "limit":
        return api_error("This job has been changed %d times, which is the most. It can't be changed again." % limit, 403)
    return jsonify(number=number, page=urls(j)["page"], edits_left=max(0, limit - j["edits"]) if j["published_at"] else None)


@bp.post("/api/jobs/<int:number>/publish")
@api_login_required
def api_publish(number: int):
    user = current_user()
    j = _own(user, number)
    if not j:
        return api_error("This job does not exist.", 404)
    if state(j) == "open":
        return jsonify(status="open")
    row, problem = _publish(user, j)
    if problem:
        return problem
    return jsonify(status=row["status"], link=urls(row)["link"])


@bp.put("/api/jobs/<int:number>/status")
@api_login_required
def api_status(number: int):
    user = current_user()
    body = _body() or {}
    if body.get("status") not in ("paused", "closed"):
        return api_error("Invalid request.", 400)
    j = _own(user, number)
    if not j:
        return api_error("This job does not exist.", 404)
    if not j["published_at"]:
        return api_error("A draft isn't published yet.", 409)
    row = repo.set_job_status(db(), user["id"], number, body["status"])
    return jsonify(status=row["status"])


@bp.delete("/api/jobs/<int:number>")
@api_login_required
def api_delete(number: int):
    user = current_user()
    if not 0 < number < NUMBER_MAX or not repo.delete_job(db(), user["id"], number):
        return api_error("This job does not exist.", 404)
    current_app.logger.info("user %s deleted job %s", user["id"], number)
    return jsonify(deleted=True)


# ---------------------------------------------------------------- public

EMPLOYMENT_TYPES = {"full_time": "FULL_TIME", "part_time": "PART_TIME", "contract": "CONTRACTOR", "internship": "INTERN",
                    "temporary": "TEMPORARY"}
SALARY_UNITS = {"hour": "HOUR", "day": "DAY", "week": "WEEK", "month": "MONTH", "year": "YEAR"}
EDUCATION_CREDENTIALS = {"secondary": "high school", "higher_secondary": "high school", "diploma": "professional certificate",
                         "bachelor": "bachelor degree", "master": "postgraduate degree", "doctorate": "postgraduate degree"}


def _html_blocks(title: str, blocks: List[Dict[str, Any]]) -> str:
    from markupsafe import escape
    if not blocks:
        return ""
    out = ["<p><strong>%s</strong></p>" % escape(title)]
    for b in blocks:
        if "list" in b:
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % escape(x) for x in b["list"]))
        else:
            out.append("<p>%s</p>" % "<br>".join(str(escape(x)) for x in b["text"].split("\n")))
    return "".join(out)


def structured_data(j: Dict[str, Any], v: Dict[str, Any], place: Optional[Dict[str, str]]) -> List[Dict[str, Any]]:
    """JobPosting and breadcrumbs (JSON-LD) for a job in Find jobs; the same facts the page shows."""
    from markupsafe import escape
    description = "".join((
        "<p>%s</p>" % "<br>".join(str(escape(x)) for x in j["company_about"].split("\n")) if j["company_about"] else "",
        _html_blocks("Duties", v["duties_blocks"]), _html_blocks("Requirements and skills", v["requirements_blocks"]),
        _html_blocks("Benefits", v["benefits_blocks"]),
        "<p><strong>Working hours:</strong> %s</p>" % escape(j["hours"]) if j["hours"] else ""))
    org: Dict[str, Any] = {"@type": "Organization", "name": j["company"]}
    if j["company_site"]:
        org["sameAs"] = j["company_site"]
    if v["logo"]:
        org["logo"] = base_url() + v["logo"]
    posting: Dict[str, Any] = {
        "@context": "https://schema.org/", "@type": "JobPosting", "title": j["title"], "description": description or j["title"],
        "identifier": {"@type": "PropertyValue", "name": j["company"], "value": str(j["number"])},
        "datePosted": j["published_at"].astimezone(timezone(timedelta(minutes=j["utc_offset"]))).date().isoformat(),
        "validThrough": ends_at(j).astimezone(timezone.utc).isoformat(timespec="seconds"),
        "employmentType": EMPLOYMENT_TYPES.get(j["job_type"], "OTHER"), "hiringOrganization": org, "directApply": True,
        "url": v["link"]}
    if j["workplace"] == "remote":
        posting["jobLocationType"] = "TELECOMMUTE"
        posting["applicantLocationRequirements"] = [{"@type": "Country", "name": country_name(c)} for c in j["remote_from"] if country_name(c)]
    else:
        address = {"@type": "PostalAddress", "addressCountry": j["country"]}
        if j["city"]:
            address["addressLocality"] = j["city"]
        posting["jobLocation"] = {"@type": "Place", "address": address}
    if j["salary_kind"] != "negotiable":
        value: Dict[str, Any] = {"@type": "QuantitativeValue", "unitText": SALARY_UNITS.get(j["salary_period"], "MONTH")}
        if j["salary_kind"] == "range":
            value.update(minValue=j["salary_min"], maxValue=j["salary_max"])
        else:
            value["value"] = j["salary_min"]
        posting["baseSalary"] = {"@type": "MonetaryAmount", "currency": j["currency"], "value": value}
    if j["experience"]:
        posting["experienceRequirements"] = {"@type": "OccupationalExperienceRequirements", "monthsOfExperience": j["experience"] * 12}
    if j["education"] in EDUCATION_CREDENTIALS:
        posting["educationRequirements"] = {"@type": "EducationalOccupationalCredential",
                                            "credentialCategory": EDUCATION_CREDENTIALS[j["education"]]}
    crumbs = [("Find jobs", base_url() + "/jobs")] + ([(place["label"], base_url() + place["href"])] if place else []) + [(j["title"], v["link"])]
    breadcrumbs = {"@context": "https://schema.org/", "@type": "BreadcrumbList",
                   "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": name, "item": url}
                                       for i, (name, url) in enumerate(crumbs)]}
    return [posting, breadcrumbs]


def _page_headers(resp: Response, indexable: bool = False) -> Response:
    resp.headers["Content-Security-Policy"] = CSP_JOB
    if not indexable:
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "private, no-cache"
    return resp


@bp.get("/jobs/<name>")
def public_job(name: str):
    match = PATH_RE.match(name)
    if not match:
        from .find_jobs import fixed_page
        return fixed_page(name)
    number = int(match.group(1))
    j = repo.get_public_job(db(), number) if 0 < number < NUMBER_MAX else None
    if not j:
        abort(404)
    user = current_user()
    owner = bool(user and user["id"] == j["user_id"])
    if j["status"] == "draft" and not owner:
        abort(404)
    v = view(j, 0)
    if name != v["path"].rsplit("/", 1)[-1]:
        return redirect(v["path"] + ("?" + request.query_string.decode() if request.query_string else ""), 301)
    profile = repo.event_profile(db(), j["user_id"], j["profile_id"])
    from .job_applications import form_token
    from . import find_jobs
    listed = v["state"] == "open" and repo.job_is_listed(db(), number)
    place = find_jobs.place_link(j) if listed else None
    resp = Response(render_template("job_public.html", j=v, owner=owner, contact=contact_view(j, profile, True),
                                    reasons=REPORT_REASONS, form=form_of(j), education=EDUCATION, starts=START_CHOICES,
                                    periods=PERIODS, token=form_token(number) if v["state"] == "open" else "",
                                    confirm_email=_emails_on(), base_url=base_url(), listed=listed,
                                    similar=find_jobs.similar(j) if listed else [], place_link=place,
                                    ld=structured_data(j, v, place) if listed else None))
    return _page_headers(resp, listed)


def _emails_on() -> bool:
    from .job_applications import emails_allowed
    return emails_allowed()


@bp.get("/job-logo/<int:number>.png")
def logo(number: int):
    row = repo.get_job_logo(db(), number) if 0 < number < NUMBER_MAX else None
    if not row:
        abort(404)
    resp = Response(bytes(row["logo"]), mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable" if request.args.get("v") else "public, max-age=300"
    return resp


@bp.post("/api/jobs/<int:number>/report")
def api_report(number: int):
    body = _body()
    if body is None:
        return api_error("Invalid request.", 400)
    j = repo.get_public_job(db(), number) if 0 < number < NUMBER_MAX else None
    if not j or j["status"] == "draft":
        return api_error("This job does not exist.", 404)
    if body.get("reason") not in REPORT_REASONS:
        return api_error("Choose what is wrong with this job.", 400, "reason")
    try:
        details = validate_multiline("details", "The details", body.get("details"), DETAILS_LIMIT)
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if limited("job_report", client_ip()):
        return api_error("Too many reports. Please try again later.", 429)
    visitor = hashlib.sha256((current_app.config["SECRET_KEY"] + "|job-report|" + client_ip()).encode()).hexdigest()
    if not repo.add_job_report(db(), j["id"], visitor, body["reason"], details):
        return jsonify(reported=True, again=True)
    current_app.logger.info("job %s was reported: %s", number, body["reason"])
    return jsonify(reported=True)

