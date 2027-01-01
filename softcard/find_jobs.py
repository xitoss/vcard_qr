"""Find jobs: the public list of open jobs, no account needed (IMPROVEMENTS.md, U2).

  GET /jobs                         every listed job, with search, filters, sorting and page numbers
  GET /jobs/<country>               fixed pages for useful searches: /jobs/bangladesh, /jobs/remote,
  GET /jobs/<country>/<city>        /jobs/internship, /jobs/bangladesh/dhaka ...
  GET /sitemap-jobs.xml             the list, fixed pages with enough jobs, and every listed job with its change date

A job is listed when it is open, its owner left "Show in Find jobs and on Google" on, it is approved and
not hidden (repo.JOB_LISTED). /jobs and the fixed pages are open to search engines; a fixed page only with
at least FIXED_MIN jobs, and any page with search words or filters in its address is "noindex".
/jobs/<words>-<number> is a job's own page (jobs.py), which hands other names to fixed_page().
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

from flask import Blueprint, Response, abort, current_app, g, render_template, request
from markupsafe import escape

from . import jobs, repo
from .auth import db
from .countries import COUNTRIES, CURRENCIES
from .validation import normalize_text

bp = Blueprint("find_jobs", __name__)

PER_PAGE = 20
MOST = 5000                         # jobs read for one list
FIXED_MIN = 5                       # a fixed page is indexable from this many jobs
POSTED = {"1": ("Last 24 hours", 1), "3": ("Last 3 days", 3), "7": ("Last 7 days", 7), "30": ("Last 30 days", 30)}
SORTS = {"newest": "Newest", "deadline": "Last date to apply"}
EXPERIENCE = ((0, "No experience"), (1, "Up to 1 year"), (2, "Up to 2 years"), (3, "Up to 3 years"), (5, "Up to 5 years"),
              (10, "Up to 10 years"))
EDU_ORDER = list(jobs.EDUCATION)    # "", secondary ... doctorate
FILTER_KEYS = ("q", "where", "type", "workplace", "country", "city", "exp", "edu", "cur", "min", "neg", "posted", "sort")


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


COUNTRY_SLUGS = {slug(name): code for code, name in COUNTRIES.items()}
TYPE_SLUGS = {key.replace("_", "-"): key for key in jobs.JOB_TYPES}
TYPE_PAGES = {"full_time": "Full-time jobs", "part_time": "Part-time jobs", "contract": "Contract jobs",
              "internship": "Internships", "temporary": "Temporary jobs"}


# ------------------------------------------------------------------ filters

def _int(value: Any, low: int, high: int) -> Optional[int]:
    text = str(value or "").strip().replace(",", "")
    if not text.isdecimal():
        return None
    n = int(text)
    return n if low <= n <= high else None


def filters(args: Any) -> Dict[str, Any]:
    f: Dict[str, Any] = {
        "q": normalize_text(args.get("q", ""))[:100], "where": normalize_text(args.get("where", ""))[:80],
        "type": args.get("type", "") if args.get("type", "") in jobs.JOB_TYPES else "",
        "workplace": args.get("workplace", "") if args.get("workplace", "") in jobs.WORKPLACES else "",
        "country": args.get("country", "").upper() if args.get("country", "").upper() in COUNTRIES else "",
        "city": normalize_text(args.get("city", ""))[:80],
        "exp": args.get("exp", "") if args.get("exp", "") in {str(n) for n, _ in EXPERIENCE} else "",
        "edu": args.get("edu", "") if args.get("edu", "") in jobs.EDUCATION and args.get("edu") else "",
        "cur": args.get("cur", "").upper() if args.get("cur", "").upper() in CURRENCIES else "",
        "min": _int(args.get("min"), 1, 10 ** 10), "neg": "neg" not in args or "1" in args.getlist("neg"),
        "posted": args.get("posted", "") if args.get("posted", "") in POSTED else "",
        "sort": args.get("sort", "newest") if args.get("sort", "newest") in SORTS else "newest",
    }
    if f["min"] is not None and not f["cur"]:
        f["min"] = None                         # a salary only means something in one currency
    return f


def _words(text: str) -> List[str]:
    return [w for w in re.split(r"\s+", text.lower()) if w]


def _monthly(j: Dict[str, Any]) -> Optional[int]:
    """The highest salary of the job (for "at least ..."), None when negotiable."""
    if j["salary_kind"] == "negotiable":
        return None
    return j["salary_max"] if j["salary_kind"] == "range" else j["salary_min"]


def matches(j: Dict[str, Any], f: Dict[str, Any], now: datetime) -> bool:
    if f["type"] and j["job_type"] != f["type"]:
        return False
    if f["workplace"] and j["workplace"] != f["workplace"]:
        return False
    if f["country"] and j["country"] != f["country"] and f["country"] not in (j["remote_from"] or []):
        return False
    if f["city"] and slug(j["city"]) != slug(f["city"]):
        return False
    if f["exp"] and (j["experience"] or 0) > int(f["exp"]):
        return False
    if f["edu"] and EDU_ORDER.index(j["education"] or "") > EDU_ORDER.index(f["edu"]):
        return False
    if f["cur"]:
        if j["salary_kind"] == "negotiable":
            if not f["neg"]:
                return False
        elif j["currency"] != f["cur"] or (f["min"] is not None and (_monthly(j) or 0) < f["min"]):
            return False
    elif not f["neg"] and j["salary_kind"] == "negotiable":
        return False
    if f["posted"] and j["published_at"] < now - timedelta(days=POSTED[f["posted"]][1]):
        return False
    if f["q"]:
        text = " ".join((j["title"], j["company"], j["duties"], j["requirements"])).lower()
        if not all(w in text for w in _words(f["q"])):
            return False
    if f["where"]:
        place = " ".join((j["city"], jobs.country_name(j["country"]), "remote" if j["workplace"] == "remote" else "",
                          " ".join(jobs.country_name(c) for c in j["remote_from"] or []))).lower()
        if not all(w in place for w in _words(f["where"])):
            return False
    return True


def card(j: Dict[str, Any]) -> Dict[str, Any]:
    """What one job shows in the list."""
    u = jobs.urls(j)
    return dict(j, path=u["path"], logo=u["logo"], location=jobs.location_text(j), salary=jobs.salary_text(j),
                type_label=jobs.JOB_TYPES.get(j["job_type"], ""), workplace_label=jobs.WORKPLACES.get(j["workplace"], ""),
                posted=jobs.day_text(j["published_at"], j["utc_offset"], False),
                until=jobs.day_text(j["apply_until"], j["utc_offset"], False))


def _query(f: Dict[str, Any], **change: Any) -> str:
    """The filters as a query string (only what differs from the defaults)."""
    f = dict(f, **change)
    parts: List[Tuple[str, Any]] = []
    for key in FILTER_KEYS:
        value = f.get(key)
        if key == "neg":
            if value is False:
                parts.append(("neg", "0"))
        elif key == "sort":
            if value and value != "newest":
                parts.append(("sort", value))
        elif value not in ("", None):
            parts.append((key, value))
    if change.get("page", 1) and change.get("page", 1) > 1:
        parts.append(("page", change["page"]))
    return urlencode(parts)


def _chips(f: Dict[str, Any], preset: Dict[str, Any]) -> List[Dict[str, str]]:
    """The active filters, each with a link that removes it."""
    labels = {"q": lambda v: "“%s”" % v, "where": lambda v: "In %s" % v, "type": lambda v: jobs.JOB_TYPES[v],
              "workplace": lambda v: jobs.WORKPLACES[v], "country": lambda v: COUNTRIES[v], "city": lambda v: v,
              "exp": lambda v: dict((str(n), t) for n, t in EXPERIENCE)[v] + " of experience",
              "edu": lambda v: "Up to " + jobs.EDUCATION[v].lower(), "posted": lambda v: POSTED[v][0]}
    out = []
    for key, label in labels.items():
        if f[key] and key not in preset:
            out.append({"label": label(f[key]), "href": "?" + _query(f, **{key: ""})})
    if f["cur"]:
        text = "Salary in %s" % f["cur"] + (" from %s" % "{:,}".format(f["min"]) if f["min"] else "")
        out.append({"label": text, "href": "?" + _query(f, cur="", min=None)})
    if not f["neg"]:
        out.append({"label": "Without negotiable salary", "href": "?" + _query(f, neg=True)})
    return out


def _counts(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Links to related fixed pages, with how many jobs each has."""
    countries: Dict[str, int] = {}
    cities: Dict[Tuple[str, str], List[Any]] = {}
    types: Dict[str, int] = {}
    remote = 0
    for j in rows:
        types[j["job_type"]] = types.get(j["job_type"], 0) + 1
        if j["workplace"] == "remote":
            remote += 1
            continue
        if j["country"]:
            countries[j["country"]] = countries.get(j["country"], 0) + 1
            if j["city"]:
                key = (j["country"], slug(j["city"]))
                cities.setdefault(key, [j["city"], 0])[1] += 1
    return {
        "countries": sorted(({"label": COUNTRIES[c], "href": "/jobs/" + slug(COUNTRIES[c]), "n": n, "code": c}
                             for c, n in countries.items()), key=lambda x: (-x["n"], x["label"]))[:12],
        "cities": sorted(({"label": "%s, %s" % (name, COUNTRIES[c]), "href": "/jobs/%s/%s" % (slug(COUNTRIES[c]), s), "n": n,
                           "code": c, "city": name} for (c, s), (name, n) in cities.items() if s),
                         key=lambda x: (-x["n"], x["label"]))[:12],
        "types": [{"label": TYPE_PAGES[t], "href": "/jobs/" + t.replace("_", "-"), "n": types[t]} for t in jobs.JOB_TYPES if types.get(t)],
        "remote": remote,
    }


# -------------------------------------------------------------------- pages

def _page(preset: Dict[str, Any], heading: str, intro: str, title: str, description: str, path: str):
    """One list page. preset: the filters a fixed page stands for (country, city, type or workplace)."""
    all_rows = repo.listed_jobs(db(), MOST)
    f = filters(request.args)
    f.update(preset)
    now = datetime.now(timezone.utc)
    rows = [j for j in all_rows if matches(j, f, now)]
    if f["sort"] == "deadline":
        rows.sort(key=lambda j: j["apply_until"])
    page = _int(request.args.get("page"), 1, 100000) or 1
    pages = max(1, (len(rows) + PER_PAGE - 1) // PER_PAGE)
    if page > pages:
        page = pages
    shown = [card(j) for j in rows[(page - 1) * PER_PAGE:page * PER_PAGE]]
    extra = [k for k in request.args if k != "page"]
    fixed = bool(preset)
    indexable = not extra and (not fixed or len(rows) >= FIXED_MIN)
    canonical = jobs.base_url() + path + ("?page=%d" % page if page > 1 else "")
    if indexable:
        g.public_page = {"url": canonical, "image": jobs.base_url() + current_app.extensions["softcard.asset"]("images/previews/home.jpg")}
    base = {k: v for k, v in f.items() if k not in preset}
    page_link = lambda n: path + ("?" + _query(base, page=n) if _query(base, page=n) else "")
    countries_with_jobs = sorted({j["country"] for j in all_rows if j["country"]} | ({f["country"]} if f["country"] else set()),
                                 key=lambda c: COUNTRIES[c])
    cities = sorted({j["city"] for j in all_rows if j["city"] and (not f["country"] or j["country"] == f["country"])}, key=str.lower)
    return render_template(
        "find_jobs.html", jobs=shown, total=len(rows), f=f, preset=preset, chips=_chips(f, preset), heading=heading,
        intro=intro, title=title, description=description, path=path, page=page, pages=pages, page_link=page_link,
        sort_link=lambda s: path + ("?" + _query(base, sort=s) if _query(base, sort=s) else ""), clear=path, related=_counts(all_rows),
        types=jobs.JOB_TYPES, workplaces=jobs.WORKPLACES, education=jobs.EDUCATION, experience=EXPERIENCE,
        posted=POSTED, sorts=SORTS, currencies=sorted({j["currency"] for j in all_rows if j["salary_kind"] != "negotiable"}),
        countries=[(c, COUNTRIES[c]) for c in countries_with_jobs], cities=cities[:200], countries_all=COUNTRIES,
        filtered=bool(extra), active=sum(1 for c in _chips(f, preset)), indexable=indexable)


@bp.get("/jobs")
def find_jobs():
    return _page({}, "Find jobs", "Open jobs from employers on Softcard. Apply in a few minutes, no account needed.",
                 "Find jobs: open jobs, apply without an account · Softcard",
                 "Search open jobs by title, skill, company, city or country. Apply in a few minutes, without an account.",
                 "/jobs")


def fixed_page(name: str):
    """A fixed list page for a job type, remote jobs or a country (called by jobs.public_job)."""
    if name == "remote":
        return _page({"workplace": "remote"}, "Remote jobs", "Jobs you can do from home or anywhere. Check where applicants can be from.",
                     "Remote jobs: work from anywhere · Softcard",
                     "Open remote jobs from employers on Softcard. See where applicants can be from, then apply without an account.",
                     "/jobs/remote")
    if name in TYPE_SLUGS:
        key = TYPE_SLUGS[name]
        return _page({"type": key}, TYPE_PAGES[key], "Open %s from employers on Softcard." % TYPE_PAGES[key].lower(),
                     "%s · Softcard" % TYPE_PAGES[key],
                     "Find open %s by title, skill, company or city, and apply without an account." % TYPE_PAGES[key].lower(),
                     "/jobs/" + name)
    if name in COUNTRY_SLUGS:
        code = COUNTRY_SLUGS[name]
        country = COUNTRIES[code]
        return _page({"country": code}, "Jobs in %s" % country, "Open jobs in %s, and remote jobs open to applicants from %s." % (country, country),
                     "Jobs in %s · Softcard" % country,
                     "Find open jobs in %s by title, skill, company or city. Apply in a few minutes, without an account." % country,
                     "/jobs/" + name)
    abort(404)


@bp.get("/jobs/<country>/<city>")
def city_page(country: str, city: str):
    code = COUNTRY_SLUGS.get(country)
    if not code or slug(city) != city or not city:
        abort(404)
    name = next((j["city"] for j in repo.listed_jobs(db(), MOST) if j["country"] == code and slug(j["city"]) == city),
                city.replace("-", " ").title())
    place = "%s, %s" % (name, COUNTRIES[code])
    return _page({"country": code, "city": name}, "Jobs in %s" % name, "Open jobs in %s." % place,
                 "Jobs in %s · Softcard" % place,
                 "Find open jobs in %s by title, skill or company. Apply in a few minutes, without an account." % place,
                 "/jobs/%s/%s" % (country, city))


def similar(j: Dict[str, Any], most: int = 5) -> List[Dict[str, Any]]:
    """Up to `most` other listed jobs like this one: the same type and place first."""
    rows = [r for r in repo.listed_jobs(db(), MOST) if r["number"] != j["number"]]

    def score(r: Dict[str, Any]) -> int:
        return ((3 if r["country"] == j["country"] and j["country"] else 0) + (2 if slug(r["city"]) == slug(j["city"]) and j["city"] else 0)
                + (2 if r["job_type"] == j["job_type"] else 0) + (1 if r["workplace"] == j["workplace"] else 0)
                + (2 if set(_words(r["title"])) & set(_words(j["title"])) else 0))
    rows = [r for r in rows if score(r) >= 4]
    rows.sort(key=lambda r: -score(r))
    return [card(r) for r in rows[:most]]


def place_link(j: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """The fixed page of the job's city (or remote jobs), for the job page."""
    if j["workplace"] == "remote":
        return {"label": "Remote jobs", "href": "/jobs/remote"}
    if j["country"] in COUNTRIES and j["city"] and slug(j["city"]):
        return {"label": "Jobs in %s" % j["city"], "href": "/jobs/%s/%s" % (slug(COUNTRIES[j["country"]]), slug(j["city"]))}
    if j["country"] in COUNTRIES:
        return {"label": "Jobs in %s" % COUNTRIES[j["country"]], "href": "/jobs/" + slug(COUNTRIES[j["country"]])}
    return None


SITEMAP_JOBS = 45_000


@bp.get("/sitemap-jobs.xml")
def sitemap():
    rows = repo.listed_jobs(db(), MOST)
    site = jobs.base_url()
    entries = []
    newest = max((j["updated_at"] for j in rows), default=None)
    entries.append("<url><loc>%s/jobs</loc>%s</url>" % (escape(site), "<lastmod>%s</lastmod>" % newest.date().isoformat() if newest else ""))
    related = _counts(rows)
    fixed = [x["href"] for x in related["countries"] + related["cities"] + related["types"] if x["n"] >= FIXED_MIN]
    if related["remote"] >= FIXED_MIN:
        fixed.append("/jobs/remote")
    entries += ["<url><loc>%s%s</loc></url>" % (escape(site), escape(path)) for path in fixed]
    for j in repo.listed_jobs_for_sitemap(db(), SITEMAP_JOBS):
        entries.append("<url><loc>%s%s</loc><lastmod>%s</lastmod></url>"
                       % (escape(site), escape(jobs.urls(dict(j, has_logo=False))["path"]), j["updated_at"].date().isoformat()))
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n'
            % "\n".join(entries))
    resp = Response(body, mimetype="application/xml")
    resp.headers["Cache-Control"] = "public, max-age=900"
    return resp
