"""Alive profiles (plan W): a profile page with a 3D character that introduces the owner.

They're separate from normal profiles: their own link, details (copied from a profile when made),
character and limits. Premium (the trial included) can have usage.limits()["premium_alive"] (1).
When the owner's Premium ends, the page is "out of energy": no details, a tired character and a
"Wish me luck" button. When Premium starts again it comes back, and thanks the people who wished.

  GET    /sample                        the sample alive profile ("Your Name", placeholder details)
  GET    /sample/contact.vcf            its Save contact file
  GET    /a/<code or address>           an alive profile (?view=plain: the same details as a simple page)
  GET    /a/<key>/contact.vcf           its Save contact file (not while out of energy)
  GET    /a/<key>/photo                 the photo, copied from the profile or uploaded in the creator
  GET    /a/<key>/logo.png              the company logo, the same way
  GET    /a/<key>/still.webp            the still picture of the character, made by the creator
  GET    /a/<key>/preview.jpg           the link preview picture (WhatsApp, social media), made by the creator
  POST   /a/<key>/wish                  "Wish me luck", once per visitor per day
  GET    /dashboard/animated-profile               the owner's alive profile, or what Basic users see
  GET    /dashboard/animated-profile/<code>        the creator (Premium)
  GET    /dashboard/animated-profile/<code>/share  share it: the alive QR code, the link and the alive visiting card
  GET    /api/alive/jobs?q=             job search for the creator (alive_jobs.py)
  POST   /api/alive                     make one {from: profile slug or ""}
  PUT    /api/alive/<code>              save {details, look, choices, job_query}
  POST   /api/alive/<code>/copy         copy the details again from a profile {from}
  PUT    /api/alive/<code>/still        the still picture {png: data URL}
  PUT    /api/alive/<code>/preview      the link preview picture {jpeg: data URL}
  PUT    /api/alive/<code>/qr-design    the alive QR code's design {fg, bg, eye, body, frame, ball, logo, logo_size}
  PUT    /api/alive/<code>/address      own address {address} (Premium); DELETE removes it
  DELETE /api/alive/<code>              delete it, which frees the place for a new one

The page draws the name, Save contact, Plain view, the options and a still picture first. alive.js
then loads three.js and alive-3d.js and swaps in the 3D character (same box), or keeps the still
picture when 3D is missing, slow or "reduce motion" is on.
"""

import base64
import hashlib
import io
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request
from PIL import Image
from psycopg.types.json import Jsonb

from . import alive_jobs, alive_lines, repo, usage
from .addresses import validate_address
from .auth import api_error, api_login_required, base_url, client_ip, current_user, db, limited, login_required
from .photo import process_logo, process_photo
from .profile_schema import (BLOOD_GROUPS, LANGUAGE_LEVELS, LISTS, SKILLS_MAX, THEMES as COLOURS, display_url, full_address,
                             format_period, initials, validate_profile, visible_profile)
from .profiles import BOT_RE, CARD_DESIGNS
from .qr_design import validate_design
from .validation import ValidationError, check_text, normalize_text
from .vcard import build_vcard, file_slug

bp = Blueprint("alive", __name__)

# The heads for each gender (alive-3d.js HEADS has the same). male_c is left out: its head wears a
# police cap with a badge.
HEADS = {"male": ["male_d", "male_a", "male_b", "male_e", "male_f"],
         "female": ["female_b", "female_a", "female_c", "female_d", "female_e", "female_f"]}
# What the character sits on ('' is standing), and the extras on the head (alive-3d.js SEATS, GLASSES, BEARDS)
SEATS = ("wheelchair", "sofa", "office", "beanbag")
GLASSES = ("glasses", "sunglasses")
BEARDS = ("short", "full")
# Faces that had glasses or a beard of their own in the pack: alive-3d.js leaves those out, and looks saved
# before the Glasses and Beard choices get them as a choice, so the page looks the same.
OWN_EXTRAS = {"male_a": {"glasses": "glasses"}, "male_e": {"glasses": "glasses"}, "male_b": {"beard": "full"}}


def worn(look: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(look or {})
    for key, value in OWN_EXTRAS.get(out.get("head") or "", {}).items():
        out.setdefault(key, value)
    return out
# Where the character stands (plan W.4): key -> (name, the page colour for the browser bar). alive-3d.js
# THEMES makes the floor and the things around the character, alive.css the background.
THEMES = {"simple": "Simple", "office": "Office", "park": "Park", "terminal": "Terminal", "lab": "Lab",
          "stadium": "Stadium", "space": "Space", "classroom": "Classroom", "kitchen": "Kitchen",
          "workshop": "Workshop", "studio": "Studio"}
THEME_COLOURS = {"simple": "#d5f0ea", "office": "#efe4d6", "park": "#dcefe6", "terminal": "#111827", "lab": "#e0f2fe",
                 "stadium": "#dbeafe", "space": "#1e1b4b", "classroom": "#f5ecd7", "kitchen": "#eef2f7",
                 "workshop": "#e7dccd", "studio": "#ede9fe"}
DARK_THEMES = ("terminal", "space")          # light text on the page background
# The theme suggested for each job group; the owner can choose any theme for any character.
GROUP_THEMES = {
    "office": ("business", "finance", "legal", "engineering", "realestate", "sales", "shops", "public"),
    "classroom": ("education", "students"),
    "kitchen": ("food",),
    "workshop": ("trades",),
    "studio": ("music", "creative", "photography", "gaming"),
    "park": ("agriculture", "logistics", "travel", "community", "home"),
    "terminal": ("technology",),
    "lab": ("healthcare", "science"),
    "stadium": ("sports",),
}


def suggested_theme(character: str) -> str:
    group = alive_jobs.CHARACTERS[alive_jobs.find(character)][1]
    return next((t for t, groups in GROUP_THEMES.items() if group in groups), "simple")
# The body model of each outfit, per gender (alive-3d.js OUTFITS has the same, with the colour areas).
OUTFIT_MODELS: Dict[str, Dict[str, str]] = {
    "suit": {"male": "male_d", "female": "female_d"},
    "smart": {"male": "male_d", "female": "female_b"},
    "casual": {"male": "male_a", "female": "female_a"},
    "coat": {"male": "male_e", "female": "female_e"},
    "hivis": {"male": "male_e", "female": "female_f"},
    "sport": {"male": "male_b", "female": "female_b"},
    "chef": {"male": "male_e", "female": "female_e"},
    "overalls": {"male": "male_f", "female": "female_f"},
    "uniform": {"male": "male_c", "female": "female_d"},
    "apron": {"male": "male_b", "female": "female_b"},
}
ALL_MODELS = sorted({m for g in OUTFIT_MODELS.values() for m in g.values()} | {m for g in HEADS.values() for m in g})
GREETING_MAX = 160
THANKS_DAYS = 3                                # how long the thank-you shows after Premium is back
HEX = re.compile(r"^#[0-9a-f]{6}$")
STILL_MAX = 300_000                            # bytes of the PNG the creator sends
PREVIEW_SIZE = (1200, 630)                     # the link preview picture
PREVIEW_MAX = 600_000                          # bytes of the JPEG the creator sends

# The sections an alive profile can show, in their default order (plan W.5).
SECTIONS: List[Dict[str, str]] = [
    {"key": "photo", "label": "Photo", "move": "point"},
    {"key": "about", "label": "About me", "move": "point"},
    {"key": "contact", "label": "Contact", "move": "card"},
    {"key": "work", "label": "Work", "move": "work"},
    {"key": "experience", "label": "Experience", "move": "nod"},
    {"key": "education", "label": "Education", "move": "nod"},
    {"key": "skills", "label": "Skills", "move": "point"},
    {"key": "projects", "label": "Projects", "move": "point"},
    {"key": "certifications", "label": "Certifications", "move": "nod"},
    {"key": "languages", "label": "Languages", "move": "nod"},
    {"key": "links", "label": "Links", "move": "point"},
]

# Placeholder details only: never a made-up person.
SAMPLE: Dict[str, Any] = {
    "name": "Your Name",
    "initials": "YN",
    "title": "Your Job Title",
    "company": "Your Company Name",
    "about": ("This is where you tell visitors who you are, what you do and what you enjoy. "
              "Two or three short sentences are enough. Your character reads it out for you."),
    "phone": "+1 555 0100",
    "email": "you@example.com",
    "website": "https://example.com",
    "location": "Your City",
    "experience": [
        {"role": "Your Job Title", "place": "Your Company Name", "years": "2022 – now"},
        {"role": "Your Earlier Job Title", "place": "Your Earlier Company", "years": "2019 – 2022"},
    ],
    "education": [
        {"what": "Your Degree", "where": "Your University", "years": "2015 – 2019"},
    ],
    "skills": ["Communication", "Teamwork", "Problem solving", "Planning", "Customer care", "Leadership"],
    "projects": [
        {"name": "Your Project", "text": "One line about what you made and why it matters."},
        {"name": "Your Other Project", "text": "Another short line about your work."},
    ],
    "certifications": [
        {"name": "Your Certificate", "by": "The Organisation That Gave It", "year": "2023"},
    ],
    "languages": [
        {"name": "English", "level": "Fluent"},
        {"name": "Malay", "level": "Fluent"},
    ],
    "links": [
        {"label": "Website", "url": "https://example.com"},
        {"label": "LinkedIn", "url": "https://www.linkedin.com/"},
    ],
    # The character and where it stands (plan W.1 and W.4).
    "look": {"character": "general", "gender": "male", "skin": 2, "hair": "#3a2a22", "outfit": "#2b3445",
             "shoes": "#1f2430", "colour": "#14b8a6", "wheelchair": False},
    "theme": "simple",
    "accent": "teal",
    "still": "alive/still/sample.webp",
}

DEFAULT_SECTIONS = [s["key"] for s in SECTIONS]


# ------------------------------------------------------------ details -> the page

def _years(start: str, end: str, current: bool = False) -> str:
    a, b = format_period(start or ""), "now" if current else format_period(end or "")
    return " – ".join(x for x in (a, b) if x)


def present(data: Dict[str, Any], choices: Dict[str, Any], photo: str = "", logo: str = "") -> Dict[str, Any]:
    """A normal-profile details dict -> what the alive page shows (the same shape as SAMPLE)."""
    d = visible_profile(data or {}, True)
    links = [{"label": i["label"], "url": i["url"]} for i in d["links"]]
    if d.get("linkedin"):
        links.insert(0, {"label": "LinkedIn", "url": d["linkedin"]})
    return {
        "name": d["name"] or "Your Name",
        "initials": initials(d["name"] or "Your Name"),
        "title": choices.get("job_title") or d["title"],
        "company": d["org"],
        "about": d["about"] or d["bio"],
        "phone": d["phone"], "email": d["email"], "website": d["website"],
        "location": ", ".join(x for x in (d["city"], d["country"]) if x),
        "photo": photo, "logo": logo,
        "experience": [{"role": e["title"], "place": e["company"], "years": _years(e.get("start"), e.get("end"), e.get("current"))}
                       for e in d["experience"]],
        "education": [{"what": ", ".join(x for x in (e.get("degree"), e.get("field")) if x) or e["school"],
                       "where": e["school"] if (e.get("degree") or e.get("field")) else "", "years": _years(e.get("start"), e.get("end"))}
                      for e in d["education"]],
        "skills": list(d["skills"]),
        "projects": [{"name": e["name"], "text": e.get("description", "")} for e in d["projects"]],
        "certifications": [{"name": e["name"], "by": e.get("issuer", ""), "year": e.get("year", "")} for e in d["certifications"]],
        "languages": [{"name": e["name"], "level": e.get("level", "")} for e in d["languages"]],
        "links": links,
    }


def _has(profile: Dict[str, Any], key: str) -> bool:
    if key == "photo":
        return True                            # initials when there is no photo
    if key == "work":
        return bool(profile.get("title") or profile.get("company"))
    if key == "contact":
        return bool(profile.get("phone") or profile.get("email") or profile.get("website"))
    return bool(profile.get(key))


def _model(look: Dict[str, Any], character: str) -> str:
    """The body model the page loads first: the outfit of the character the 3D shows."""
    outfit = alive_jobs.CHARACTERS[alive_jobs.resolve(character)][2]
    return "alive/chars/%s.glb" % OUTFIT_MODELS[outfit]["female" if look.get("gender") == "female" else "male"]


def _page(profile: Dict[str, Any], look: Dict[str, Any], choices: Dict[str, Any], links: Dict[str, str],
          still: str, mode: str = "live", thanks: int = 0, og_image: str = "") -> str:
    order = [k for k in (choices.get("sections") or DEFAULT_SECTIONS) if k in DEFAULT_SECTIONS]
    by_key = {s["key"]: s for s in SECTIONS}
    sections = [by_key[k] for k in order if _has(profile, k)]
    if mode == "live" and request.args.get("view") == "plain":
        return render_template("alive/plain.html", p=profile, sections=sections, links=links)
    lines = alive_lines.filled(profile)
    if choices.get("greeting"):
        lines["greet"] = lines["greet"] + [choices["greeting"]]      # the owner's own, now and then
    if thanks:
        lines["greet"] = [alive_lines.count_line(l, thanks) for l in alive_lines.LINES["thanks"]]
    if mode == "tired":
        lines = {"greet": alive_lines.filled(profile)["tired"], "wished": alive_lines.LINES["wished"]}
        sections = []
    theme = choices.get("theme") if choices.get("theme") in THEMES else "simple"
    look = dict(worn(look), character=alive_jobs.resolve(choices.get("character", "general")), theme=theme)
    p = dict(profile, theme=theme, theme_colour=THEME_COLOURS[theme], dark=theme in DARK_THEMES, still=still, listed=bool(choices.get("listed")),
             accent=choices.get("accent") if choices.get("accent") in COLOURS else "teal")
    return render_template("alive/page.html", p=p, sections=sections, links=links, lines=lines, look=look,
                           model=_model(look, choices.get("character", "general")), mode=mode, thanks=thanks,
                           og_image=og_image)


@bp.get("/sample")
def sample() -> str:
    choices = {"theme": SAMPLE["theme"], "character": "general", "listed": True}
    return _page(SAMPLE, SAMPLE["look"], choices, {"self": "/sample", "plain": "/sample?view=plain", "vcf": "/sample/contact.vcf"},
                 asset_path(SAMPLE["still"]))


def asset_path(path: str) -> str:
    return current_app.extensions["softcard.asset"](path)


def _vcard(p: Dict[str, Any], uid: str, link: str) -> Response:
    text = build_vcard({"name": p["name"], "title": p["title"], "org": p["company"], "phone": p["phone"],
                        "email": p["email"], "website": p["website"] or link}, uid, None)
    resp = Response(text)
    resp.headers["Content-Type"] = "text/vcard; charset=utf-8"
    resp.headers["Content-Disposition"] = 'inline; filename="%s.vcf"' % (re.sub(r"[^a-z0-9]+", "-", p["name"].lower()).strip("-") or "contact")
    resp.headers["Cache-Control"] = "private, no-cache"
    return resp


@bp.get("/sample/contact.vcf")
def sample_vcf() -> Response:
    resp = _vcard(SAMPLE, "softcard-alive-sample", "")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


# ------------------------------------------------------------ the database

COLUMNS = ("a.id, a.user_id, a.code, a.address, a.source_slug, a.data, a.look, a.choices, a.photo IS NOT NULL AS has_photo, a.logo IS NOT NULL AS has_logo, "
           "a.still IS NOT NULL AS has_still, a.preview IS NOT NULL AS has_preview, a.qr_design, "
           "a.thanks_count, a.thanks_from, a.wishes_thanked, a.created_at, a.updated_at, a.view_count, a.save_count, a.opens")
STATS_DAYS = 30


def _public(key: str) -> Optional[Dict[str, Any]]:
    return db().one("SELECT " + COLUMNS + ", " + repo.PREMIUM_EXPR + " AS premium FROM alive_profiles a JOIN users u ON u.id = a.user_id "
                    "WHERE (a.address = %s OR a.code = %s) AND u.disabled_at IS NULL ORDER BY a.address = %s DESC LIMIT 1",
                    (key, key, key))


def _own(user_id: int, code: str) -> Optional[Dict[str, Any]]:
    return db().one("SELECT " + COLUMNS + " FROM alive_profiles a WHERE a.user_id = %s AND a.code = %s", (user_id, code))


def _mine(user_id: int) -> List[Dict[str, Any]]:
    return db().all("SELECT " + COLUMNS + ", (SELECT count(*) FROM alive_wishes w WHERE w.alive_id = a.id "
                    "AND w.created_at > coalesce(a.wishes_thanked, '-infinity')) AS wishes, "
                    "(SELECT count(*) FROM alive_wishes w WHERE w.alive_id = a.id) AS wishes_all, "
                    "(SELECT coalesce(sum(d.views), 0) FROM alive_daily d WHERE d.alive_id = a.id "
                    "AND d.day > (now() AT TIME ZONE 'UTC')::date - " + str(STATS_DAYS) + ") AS views_recent "
                    "FROM alive_profiles a WHERE a.user_id = %s ORDER BY a.created_at", (user_id,))


def _pending_wishes(alive_id: int, since: Optional[datetime]) -> int:
    row = db().one("SELECT count(*) AS n FROM alive_wishes WHERE alive_id = %s AND created_at > coalesce(%s, '-infinity'::timestamptz)",
                   (alive_id, since))
    return int(row["n"])


def _links(row: Dict[str, Any]) -> Dict[str, str]:
    key = row["address"] or row["code"]
    return {"self": "/a/%s" % key, "plain": "/a/%s?view=plain" % key, "vcf": "/a/%s/contact.vcf" % key,
            "photo": "/a/%s/photo" % key, "logo": "/a/%s/logo.png" % key, "still": "/a/%s/still.webp" % key, "wish": "/a/%s/wish" % key, "open": "/a/%s/open" % key,
            "preview": "/a/%s/preview.jpg" % key,
            "link": "%s/a/%s" % (base_url(), key)}


# ------------------------------------------------------------ statistics

def _visitor(row: Dict[str, Any]) -> bool:
    """A person, not a program (search engines, link previews), and not the owner."""
    if BOT_RE.search(request.headers.get("User-Agent", "")) or \
            "prefetch" in (request.headers.get("Sec-Purpose", "") + request.headers.get("Purpose", "")):
        return False
    viewer = current_user()
    return not (viewer and viewer["id"] == row["user_id"])


def _count(row: Dict[str, Any], saved: bool = False) -> None:
    """A view or a saved contact: the total and today's number."""
    if request.method != "GET" or not _visitor(row):
        return
    if saved and limited("save", "alive %s %s" % (row["id"], client_ip())):     # some phones ask twice
        return
    views, saves = (0, 1) if saved else (1, 0)
    db().run("WITH counted AS (UPDATE alive_profiles SET view_count = view_count + %(v)s, save_count = save_count + %(s)s "
             "WHERE id = %(id)s RETURNING id) "
             "INSERT INTO alive_daily AS d (alive_id, day, views, saves) "
             "SELECT id, (now() AT TIME ZONE 'UTC')::date, %(v)s, %(s)s FROM counted "
             "ON CONFLICT (alive_id, day) DO UPDATE SET views = d.views + EXCLUDED.views, saves = d.saves + EXCLUDED.saves",
             {"id": row["id"], "v": views, "s": saves})


def stats(row: Dict[str, Any]) -> Dict[str, Any]:
    """What the owner sees: totals, the last 30 days and the most opened sections."""
    names = {s["key"]: s["label"] for s in SECTIONS}
    opens = sorted(((names[k], int(n)) for k, n in (row.get("opens") or {}).items() if k in names), key=lambda x: -x[1])
    return {"views": row["view_count"], "saves": row["save_count"], "recent": int(row.get("views_recent") or 0),
            "wishes": int(row.get("wishes_all") or 0), "opens": opens[:5], "most": opens[0][1] if opens else 0}


def owner_totals(user_id: int) -> Optional[Dict[str, int]]:
    """For the dashboard overview: the Animated Profile's views and saved contacts, if the account has one."""
    return db().one("SELECT sum(view_count)::int AS views, sum(save_count)::int AS saves, count(*)::int AS n "
                    "FROM alive_profiles WHERE user_id = %s HAVING count(*) > 0", (user_id,))


@bp.post("/a/<key>/open")
def opened(key: str):
    """A visitor opened a section (alive.js, once per section and page view)."""
    row = _public(key.lower())
    body = request.get_json(silent=True) or {}
    section = body.get("section")
    if not row or not row["premium"] or section not in {s["key"] for s in SECTIONS}:
        return api_error("Not found.", 404)
    if _visitor(row) and not limited("alive_open", client_ip()):
        db().run("UPDATE alive_profiles SET opens = jsonb_set(opens, ARRAY[%s], to_jsonb(coalesce((opens->>%s)::int, 0) + 1)) "
                 "WHERE id = %s", (section, section, row["id"]))
    return jsonify(ok=True)


# ------------------------------------------------------------ the public page

@bp.get("/a/<key>")
def public(key: str):
    row = _public(key.lower())
    if not row:
        abort(404)
    if row["address"] and key.lower() == row["code"]:
        return redirect("/a/%s" % row["address"], 301)
    links = _links(row)
    profile = present(row["data"], row["choices"], links["photo"] if row["has_photo"] else "", links["logo"] if row["has_logo"] else "")
    still = links["still"] if row["has_still"] else asset_path(SAMPLE["still"])
    og_image = base_url() + (links["preview"] if row["has_preview"] else still)
    _count(row)
    if not row["premium"]:
        return _page(profile, row["look"], row["choices"], links, still, mode="tired", og_image=og_image)
    thanks = 0
    pending = _pending_wishes(row["id"], row["wishes_thanked"])
    if pending:
        db().run("UPDATE alive_profiles SET thanks_count = %s, thanks_from = now(), wishes_thanked = now() WHERE id = %s",
                 (pending, row["id"]))
        thanks = pending
    elif row["thanks_from"] and row["thanks_from"] > datetime.now(timezone.utc) - timedelta(days=THANKS_DAYS):
        thanks = row["thanks_count"]
    return _page(profile, row["look"], row["choices"], links, still, thanks=thanks, og_image=og_image)


@bp.get("/a/<key>/contact.vcf")
def public_vcf(key: str) -> Response:
    row = _public(key.lower())
    if not row or not row["premium"]:
        abort(404)
    _count(row, saved=True)
    return _vcard(present(row["data"], row["choices"]), "softcard-alive-%s" % row["code"], _links(row)["link"])


def _bytes(key: str, column: str, mimetype: str) -> Response:
    row = _public(key.lower())
    if not row:
        abort(404)
    blob = db().one("SELECT " + column + " AS b FROM alive_profiles WHERE id = %s", (row["id"],))["b"]
    if blob is None or (column in ("photo", "logo") and not row["premium"]):
        abort(404)
    resp = Response(bytes(blob), mimetype=mimetype)
    resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@bp.get("/a/<key>/photo")
def public_photo(key: str) -> Response:
    return _bytes(key, "photo", "image/jpeg")


@bp.get("/a/<key>/logo.png")
def public_logo(key: str) -> Response:
    return _bytes(key, "logo", "image/png")


@bp.get("/a/<key>/still.webp")
def public_still(key: str) -> Response:
    return _bytes(key, "still", "image/webp")


@bp.get("/a/<key>/preview.jpg")
def public_preview(key: str) -> Response:
    return _bytes(key, "preview", "image/jpeg")


@bp.post("/a/<key>/wish")
def wish(key: str):
    """Counted once per visitor per day. The visitor is a hash of the IP and the day, never the IP itself."""
    row = _public(key.lower())
    if not row or row["premium"]:
        return api_error("This Animated Profile is not out of energy.", 404)
    if limited("alive_wish", client_ip()):
        return api_error("Too many wishes for now. Thank you!", 429)
    day = datetime.now(timezone.utc).date().isoformat()
    visitor = hashlib.sha256(("%s|%s|%s" % (current_app.secret_key, client_ip(), day)).encode()).hexdigest()[:32]
    db().run("INSERT INTO alive_wishes (alive_id, visitor) VALUES (%s, %s) ON CONFLICT DO NOTHING", (row["id"], visitor))
    return jsonify(ok=True)


# ------------------------------------------------------------ the owner's pages

def _allowed(user: Dict[str, Any]) -> int:
    return usage.limits()["premium_alive"] if user["plan_info"]["premium"] else 0


@bp.get("/dashboard/alive")
@bp.get("/dashboard/alive/<path:rest>")
def old_address(rest: str = ""):
    """The first addresses of these pages, before they were called Animated Profile."""
    return redirect("/dashboard/animated-profile" + ("/" + rest if rest else ""), 301)


@bp.get("/dashboard/animated-profile")
@login_required
def dashboard():
    user = current_user()
    rows = _mine(user["id"])
    return render_template("app/alive.html", items=[dict(r, links=_links(r), stats=stats(r)) for r in rows], premium=user["plan_info"]["premium"],
                           allowed=_allowed(user), profiles=repo.list_profiles(db(), user["id"]))


@bp.get("/dashboard/animated-profile/<code>")
@login_required
def creator(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        abort(404)
    if not user["plan_info"]["premium"]:
        return redirect("/dashboard/animated-profile")
    d = visible_profile(row["data"], True)
    config = {
        "code": row["code"], "links": _links(row), "address": row["address"] or "",
        "details": {k: d[k] for k in DETAIL_KEYS},
        "look": worn(row["look"]), "choices": dict(_default_choices(row["data"]), **row["choices"]),
        "source": row["source_slug"], "profiles": [{"slug": p["slug"], "label": p["label"] or p["data"].get("name") or p["slug"]}
                                                    for p in repo.list_profiles(db(), user["id"])],
        "sections": SECTIONS, "themes": THEMES, "heads": HEADS, "colours": {k: v["main"] for k, v in COLOURS.items()},
        "three": asset_path("vendor/three/three-alive.min.js"), "scene": asset_path("js/alive-3d.js"),
        "models": {m: asset_path("alive/chars/%s.glb" % m) for m in ALL_MODELS},
        "shown": {c: alive_jobs.resolve(c) for c in alive_jobs.CHARACTERS},
        "names": {c: v[0] for c, v in alive_jobs.CHARACTERS.items()},
        # every character under its group, for "Browse all jobs"
        "groups": [[name, [c for c, v in alive_jobs.CHARACTERS.items() if v[1] == g]] for g, (name, _) in alive_jobs.GROUPS.items()],
        "theme_for": {c: suggested_theme(c) for c in alive_jobs.CHARACTERS},
        "source_accent": d["accent"] if row["source_slug"] else "",
        "content": {k: d[k] for k in CONTENT_KEYS}, "lists": LIST_SPECS, "levels": LANGUAGE_LEVELS, "skills_max": SKILLS_MAX,
        "photo": _photo_link(row), "logo": _photo_link(row, "logo"), "initials": initials(d.get("name", "")),
    }
    return render_template("app/alive_edit.html", row=row, config=config, blood_groups=BLOOD_GROUPS)


@bp.get("/dashboard/animated-profile/<code>/share")
@login_required
def share(code: str):
    """The alive QR code, the link and the alive visiting card (drawn in the browser)."""
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        abort(404)
    if not user["plan_info"]["premium"]:
        return redirect("/dashboard/animated-profile")
    d, choices, look = row["data"], row["choices"] or {}, row["look"] or {}
    links = _links(row)
    accent = choices.get("accent") if choices.get("accent") in COLOURS else "teal"
    theme = choices.get("theme") if choices.get("theme") in THEMES else "simple"
    character = alive_jobs.resolve(choices.get("character", "general"))
    job = alive_jobs.CHARACTERS.get(choices.get("character", "general"), alive_jobs.CHARACTERS["general"])[0]
    config = {
        "code": row["code"], "link": links["link"], "shown": display_url(links["link"]), "address": row["address"] or "",
        "name": d.get("name", ""), "title": choices.get("job_title") or d.get("title") or job, "org": d.get("org", ""),
        "file": file_slug(d.get("name") or "alive-profile"), "design": row["qr_design"] or {},
        "accent": {k: COLOURS[accent][k] for k in ("main", "deep", "soft", "line")}, "theme": theme,
        "look": dict(worn(look), character=character, theme=theme),
        "three": asset_path("vendor/three/three-alive.min.js"), "scene": asset_path("js/alive-3d.js"),
        "models": {m: asset_path("alive/chars/%s.glb" % m) for m in ALL_MODELS},
        "model": asset_path(_model(look, choices.get("character", "general"))),
    }
    # The visiting card: the card designs of normal profiles, with these details; its codes open the Animated Profile.
    config["card"] = {
        "name": d.get("name", ""), "initials": initials(d.get("name", "")), "title": config["title"], "org": d.get("org", ""),
        "department": d.get("department", ""), "org_reg": "", "accent": accent,
        "phone": d.get("phone", ""), "email": d.get("email", ""), "website": display_url(d.get("website", "")),
        "address": full_address(d), "blood_group": d.get("blood_group", ""),
        "url": links["link"], "link": links["link"], "photo": links["photo"] if row["has_photo"] else "", "logo": links["logo"] if row["has_logo"] else "",
        "file": config["file"], "qr_design": row["qr_design"] or {}, "contact": "",
    }
    return render_template("app/alive_share.html", row=row, config=config, links=links, card_designs=CARD_DESIGNS)


# ------------------------------------------------------------ the creator's API

DETAIL_KEYS = ("name", "title", "org", "department", "bio", "about", "phone", "email", "website", "street", "city",
               "postal_code", "region", "country", "blood_group")
# the sections edited in step 6 of the creator: the lists and the skills
CONTENT_KEYS = tuple(LISTS) + ("skills",)
# what the creator needs to draw each list's fields: (key, kind, label, limit, required)
LIST_SPECS = {s: {"item": v["item"], "max": v["max"], "fields": [[k] + list(f) for k, f in v["fields"].items()]} for s, v in LISTS.items()}


def _photo_link(row: Dict[str, Any], kind: str = "photo") -> str:
    """The photo or logo for the creator, with the save time so a new one isn't taken from the cache."""
    return "%s?v=%d" % (_links(row)[kind], int(row["updated_at"].timestamp())) if row["has_" + kind] else ""


def _logo(value: Any) -> bytes:
    return process_logo(value, "logo", 400, 200_000, label="The company logo")


def _default_choices(data: Dict[str, Any]) -> Dict[str, Any]:
    accent = data.get("accent") if data.get("accent") in COLOURS else "teal"
    return {"job_title": data.get("title", ""), "character": "general", "theme": "simple", "sections": DEFAULT_SECTIONS,
            "greeting": "", "accent": accent, "listed": False}


def _copy(user_id: int, slug: str) -> Optional[Dict[str, Any]]:
    profile = repo.get_own_profile(db(), user_id, slug)
    if not profile:
        return None
    photo = repo.get_photo(db(), slug) if profile["has_photo"] else None
    logo = repo.get_logo(db(), slug) if profile["has_logo"] else None
    return {"data": profile["data"], "photo": bytes(photo["photo"]) if photo else None, "logo": bytes(logo["logo"]) if logo else None}


@bp.get("/api/alive/jobs")
@api_login_required
def api_jobs():
    return jsonify(jobs=alive_jobs.search(request.args.get("q", "")[:80]))


@bp.post("/api/alive")
@api_login_required
def api_create():
    user = current_user()
    if not user["plan_info"]["premium"]:
        return api_error("Animated Profiles are a Premium feature.", 403)
    if len(_mine(user["id"])) >= _allowed(user):
        return api_error("You already have your Animated Profile. Delete it first to make a new one.", 409)
    body = request.get_json(silent=True) or {}
    source = body.get("from") or ""
    data, photo, logo = {}, None, None
    if source:
        copied = _copy(user["id"], str(source))
        if not copied:
            return api_error("This profile does not exist.", 404)
        data, photo, logo = copied["data"], copied["photo"], copied["logo"]
    code = repo.new_slug()
    db().run("INSERT INTO alive_profiles (user_id, code, source_slug, data, look, choices, photo, logo) "
             "VALUES (%s, %s, %s, %s, '{}', %s, %s, %s)",
             (user["id"], code, source, Jsonb(data), Jsonb(_default_choices(data)), photo, logo))
    current_app.logger.info("user %s made alive profile %s", user["id"], code)
    return jsonify(code=code, edit="/dashboard/animated-profile/%s" % code)


def clean_look(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict) or raw.get("gender") not in HEADS:
        raise ValidationError("Choose male or female.", "gender")
    gender = raw["gender"]
    out: Dict[str, Any] = {"gender": gender, "head": raw.get("head") if raw.get("head") in HEADS[gender] else HEADS[gender][0]}
    skin = raw.get("skin")
    out["skin"] = skin if isinstance(skin, int) and 0 <= skin <= 5 else 2
    for key in ("hair", "outfit", "colour"):
        value = str(raw.get(key) or "").lower()
        out[key] = value if HEX.match(value) else ""
    hijab = str(raw.get("hijab") or "").lower()
    out["hijab"] = hijab if gender == "female" and HEX.match(hijab) else ""
    # the seat ('' is standing); older looks only have wheelchair: true
    seat = raw.get("seat") if raw.get("seat") in SEATS else ("wheelchair" if raw.get("wheelchair") else "")
    out["seat"] = seat
    out["wheelchair"] = seat == "wheelchair"
    out["glasses"] = raw.get("glasses") if raw.get("glasses") in GLASSES else ""
    out["beard"] = raw.get("beard") if gender == "male" and raw.get("beard") in BEARDS else ""
    out["hearing"] = bool(raw.get("hearing"))
    return out


def clean_choices(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValidationError("Invalid choices.")
    sections = raw.get("sections") if isinstance(raw.get("sections"), list) else DEFAULT_SECTIONS
    sections = [k for i, k in enumerate(sections) if k in DEFAULT_SECTIONS and k not in sections[:i]]
    if not sections:
        raise ValidationError("Show at least one section.", "sections")
    return {
        "job_title": check_text("job_title", "Job title", normalize_text(raw.get("job_title")), 100, False),
        "character": alive_jobs.find(raw.get("character")),
        "theme": raw.get("theme") if raw.get("theme") in THEMES else "simple",
        "sections": sections,
        "greeting": check_text("greeting", "Your own greeting", normalize_text(raw.get("greeting")), GREETING_MAX, False),
        "accent": raw.get("accent") if raw.get("accent") in COLOURS else "teal",
        "listed": bool(raw.get("listed")),
    }


@bp.put("/api/alive/<code>")
@api_login_required
def api_save(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    if not user["plan_info"]["premium"]:
        return api_error("Animated Profiles are a Premium feature.", 403)
    if limited("alive_save", str(user["id"])):
        return api_error("Too many changes. Please try again later.", 429)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error("Invalid request.", 400)
    try:
        # only what the creator sent changes: a detail without a field there keeps its stored value
        details = body.get("details") if isinstance(body.get("details"), dict) else {}
        content = body.get("content") if isinstance(body.get("content"), dict) else {}
        sent = dict({k: details[k] for k in DETAIL_KEYS if k in details}, **{k: content[k] for k in CONTENT_KEYS if k in content})
        data = validate_profile(dict(row["data"], **sent), True, row["data"])
        data = dict(row["data"], **{k: data[k] for k in DETAIL_KEYS + CONTENT_KEYS})
        look = clean_look(body.get("look"))
        choices = clean_choices(body.get("choices"))
        photo = process_photo(body.get("photo")) if body.get("photo") else None
        logo = _logo(body.get("logo")) if body.get("logo") else None
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    query = normalize_text(body.get("job_query"))[:alive_jobs.MISS_LENGTH].lower()
    if query and choices["character"] == "general" and not alive_jobs.search(query):
        db().run("INSERT INTO alive_job_misses (query) VALUES (%s) ON CONFLICT (query) DO UPDATE "
                 "SET count = alive_job_misses.count + 1, last_seen = now()", (query,))
    db().run("UPDATE alive_profiles SET data = %s, look = %s, choices = %s, updated_at = now() WHERE id = %s",
             (Jsonb(data), Jsonb(look), Jsonb(choices), row["id"]))
    if photo or body.get("remove_photo") is True:
        db().run("UPDATE alive_profiles SET photo = %s WHERE id = %s", (photo, row["id"]))
    if logo or body.get("remove_logo") is True:
        db().run("UPDATE alive_profiles SET logo = %s WHERE id = %s", (logo, row["id"]))
    row = _own(user["id"], code)
    return jsonify(saved=True, link=_links(row)["link"], photo=_photo_link(row), logo=_photo_link(row, "logo"))


@bp.post("/api/alive/<code>/copy")
@api_login_required
def api_copy(code: str):
    user = current_user()
    row = _own(user["id"], code)
    body = request.get_json(silent=True) or {}
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    copied = _copy(user["id"], str(body.get("from") or row["source_slug"]))
    if not copied:
        return api_error("Choose the profile to copy from.", 404)
    db().run("UPDATE alive_profiles SET data = %s, photo = %s, logo = %s, source_slug = %s, updated_at = now() WHERE id = %s",
             (Jsonb(copied["data"]), copied["photo"], copied["logo"], str(body.get("from") or row["source_slug"]), row["id"]))
    d = visible_profile(copied["data"], True)
    row = _own(user["id"], code)
    return jsonify(details={k: d[k] for k in DETAIL_KEYS}, content={k: d[k] for k in CONTENT_KEYS}, accent=d["accent"],
                   photo=_photo_link(row), logo=_photo_link(row, "logo"))


@bp.put("/api/alive/<code>/still")
@api_login_required
def api_still(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    image = _picture((request.get_json(silent=True) or {}).get("png"), "png", STILL_MAX)
    if not image or image.width > 1080 or image.height > 1080:
        return api_error("The picture is not valid.", 400)
    out = io.BytesIO()
    image.convert("RGBA").save(out, "WEBP", quality=82, method=4)
    db().run("UPDATE alive_profiles SET still = %s WHERE id = %s", (out.getvalue(), row["id"]))
    return jsonify(saved=True)


def _picture(data_url: Any, kind: str, max_bytes: int) -> Optional[Image.Image]:
    """A picture the creator made, from a data URL (kind: png or jpeg), or None. It's decoded and saved again."""
    prefix = "data:image/%s;base64," % kind
    if not isinstance(data_url, str) or not data_url.startswith(prefix) or len(data_url) > max_bytes * 4 // 3 + 64:
        return None
    try:
        image = Image.open(io.BytesIO(base64.b64decode(data_url[len(prefix):], validate=True)))
        if image.format != {"png": "PNG", "jpeg": "JPEG"}[kind]:
            return None
        image.load()
        return image
    except Exception:  # noqa: BLE001 - any bad picture is the same answer
        return None


@bp.put("/api/alive/<code>/preview")
@api_login_required
def api_preview(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    image = _picture((request.get_json(silent=True) or {}).get("jpeg"), "jpeg", PREVIEW_MAX)
    if not image or image.size != PREVIEW_SIZE:
        return api_error("The picture is not valid.", 400)
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    db().run("UPDATE alive_profiles SET preview = %s WHERE id = %s", (out.getvalue(), row["id"]))
    return jsonify(saved=True)


@bp.put("/api/alive/<code>/qr-design")
@api_login_required
def api_qr_design(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    if not user["plan_info"]["premium"]:
        return api_error("Animated Profiles are a Premium feature.", 403)
    try:
        design = validate_design(request.get_json(silent=True))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    db().run("UPDATE alive_profiles SET qr_design = %s WHERE id = %s", (Jsonb(design), row["id"]))
    return jsonify(design=design)


@bp.put("/api/alive/<code>/address")
@api_login_required
def api_address(code: str):
    user = current_user()
    row = _own(user["id"], code)
    if not row:
        return api_error("This Animated Profile does not exist.", 404)
    if not user["plan_info"]["premium"]:
        return api_error("Your own address is a Premium feature.", 403)
    try:
        address = validate_address((request.get_json(silent=True) or {}).get("address"))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if limited("address", str(user["id"])):
        return api_error("Too many tries. Please try again later.", 429, "address")
    if db().one("SELECT 1 FROM alive_profiles WHERE (address = %s OR code = %s) AND id <> %s", (address, address, row["id"])):
        return api_error("This address is already taken. Try another one, for example with your middle name or company.", 409, "address")
    db().run("UPDATE alive_profiles SET address = %s WHERE id = %s", (address, row["id"]))
    return jsonify(address=address, link="%s/a/%s" % (base_url(), address))


@bp.delete("/api/alive/<code>/address")
@api_login_required
def api_address_remove(code: str):
    if not db().run("UPDATE alive_profiles SET address = NULL WHERE user_id = %s AND code = %s", (current_user()["id"], code)):
        return api_error("This Animated Profile does not exist.", 404)
    return jsonify(address="")


@bp.delete("/api/alive/<code>")
@api_login_required
def api_delete(code: str):
    user = current_user()
    if not db().run("DELETE FROM alive_profiles WHERE user_id = %s AND code = %s", (user["id"], code)):
        return api_error("This Animated Profile does not exist.", 404)
    current_app.logger.info("user %s deleted alive profile %s", user["id"], code)
    return jsonify(deleted=True)
