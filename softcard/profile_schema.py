"""Profile content: schema, validation, plan gating, presentation and vCard.

A profile is stored as one JSON document (profiles.data). Every key is listed
here; anything else sent by a client is ignored.

Plans: keys in PREMIUM_KEYS are only accepted from Premium accounts and only
shown while the owner is on Premium. When a Basic account saves a profile,
its stored premium content is kept untouched (nothing is lost on a downgrade,
and it reappears after an upgrade).
"""

import base64
import datetime as dt
import re
import uuid
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from .validation import (SOCIAL_FIELDS, ValidationError, check_text, normalize_text, validate_email,
                         validate_multiline, validate_phone, validate_social, validate_telegram, validate_url,
                         validate_whatsapp)
from .professions import PROFESSIONS
from .vcard import build_vcard

# Profile themes: two colours that go together, and their lighter and darker shades.
# Stored in the profile as "accent". Every page that shows them gets them from here,
# except profile.css and app.css: test_theme_css checks that those are the same.
#   main     links, buttons and icons, readable on white (WCAG AA)
#   deep     darker, for titles and gradients
#   partner  the second colour, for decoration only
#   soft     light backgrounds, with line as their border
#   bright   text and buttons on the dark designs
THEMES = {
    "teal": {"name": "Teal", "main": "#0f766e", "deep": "#115e59", "partner": "#2dd4bf", "soft": "#f0fdfa", "line": "#ccfbf1", "bright": "#2dd4bf"},
    "blue": {"name": "Ocean", "main": "#1d4ed8", "deep": "#1e40af", "partner": "#38bdf8", "soft": "#eff6ff", "line": "#dbeafe", "bright": "#38bdf8"},
    "indigo": {"name": "Indigo", "main": "#4338ca", "deep": "#3730a3", "partner": "#818cf8", "soft": "#eef2ff", "line": "#e0e7ff", "bright": "#818cf8"},
    "violet": {"name": "Violet", "main": "#6d28d9", "deep": "#5b21b6", "partner": "#c084fc", "soft": "#f5f3ff", "line": "#ede9fe", "bright": "#c084fc"},
    "rose": {"name": "Rose", "main": "#be123c", "deep": "#9f1239", "partner": "#fb7185", "soft": "#fff1f2", "line": "#ffe4e6", "bright": "#fb7185"},
    "amber": {"name": "Amber", "main": "#b45309", "deep": "#92400e", "partner": "#fbbf24", "soft": "#fffbeb", "line": "#fef3c7", "bright": "#fbbf24"},
    "emerald": {"name": "Emerald", "main": "#047857", "deep": "#065f46", "partner": "#34d399", "soft": "#ecfdf5", "line": "#d1fae5", "bright": "#34d399"},
    "slate": {"name": "Graphite", "main": "#0f172a", "deep": "#0f172a", "partner": "#64748b", "soft": "#f1f5f9", "line": "#e2e8f0", "bright": "#cbd5e1"},
    "navy": {"name": "Navy & Gold", "main": "#1e3a8a", "deep": "#172554", "partner": "#d4a72c", "soft": "#eff3fb", "line": "#dbe3f4", "bright": "#e8c25a"},
    "charcoal": {"name": "Charcoal & Copper", "main": "#374151", "deep": "#1f2937", "partner": "#c2703d", "soft": "#f3f4f6", "line": "#e5e7eb", "bright": "#e3a271"},
    "burgundy": {"name": "Burgundy & Cream", "main": "#8b1e3f", "deep": "#6b1530", "partner": "#d9b779", "soft": "#fbf1f3", "line": "#f3dde3", "bright": "#e9c98e"},
    "forest": {"name": "Forest & Earth", "main": "#2f6b3a", "deep": "#1f4a28", "partner": "#b08850", "soft": "#f0f6f1", "line": "#d8e9db", "bright": "#c9a46a"},
    "steel": {"name": "Steel & Orange", "main": "#2f5d7c", "deep": "#1e3f56", "partner": "#f08a24", "soft": "#eef4f8", "line": "#d7e5ef", "bright": "#f6a04d"},
    "plum": {"name": "Plum & Coral", "main": "#6b2e83", "deep": "#4c1d5e", "partner": "#ff7f66", "soft": "#f7f0fa", "line": "#ecdff2", "bright": "#ff9a85"},
    "clinic": {"name": "Clinic Blue", "main": "#0e6e8c", "deep": "#0b4f66", "partner": "#7fd3e6", "soft": "#eef8fb", "line": "#d3eef5", "bright": "#8fdcec"},
    "olive": {"name": "Olive & Sand", "main": "#5a6b1f", "deep": "#3e4a14", "partner": "#d6b86a", "soft": "#f5f7ec", "line": "#e6ebcf", "bright": "#d9c27d"},
    "espresso": {"name": "Espresso", "main": "#7a4a2a", "deep": "#4e2e18", "partner": "#d39b62", "soft": "#f8f1eb", "line": "#eedfd2", "bright": "#e3b382"},
    "sunset": {"name": "Sunset", "main": "#c2410c", "deep": "#9a3412", "partner": "#a855f7", "soft": "#fff7ed", "line": "#ffedd5", "bright": "#fdba74"},
    "stone": {"name": "Warm Grey", "main": "#57534e", "deep": "#292524", "partner": "#a8a29e", "soft": "#f5f5f4", "line": "#e7e5e4", "bright": "#d6d3d1"},
}
ACCENTS = {key: t["name"] for key, t in THEMES.items()}
DEFAULT_ACCENT = "teal"
# Profile page designs: key -> name shown in the editor. All but the default are Premium.
# To add one: style it in profile-designs.css and add its picture, images/designs/<key>.webp.
DESIGNS = {
    "basic": "Basic", "split": "Split", "midnight": "Midnight", "minimal": "Minimal", "portrait": "Portrait",
    "glass": "Glass", "elegant": "Elegant", "pop": "Pop", "terminal": "Terminal", "magazine": "Magazine", "stack": "Stack",
}
DEFAULT_DESIGN = "basic"
LANGUAGE_LEVELS = ("Native", "Fluent", "Professional", "Intermediate", "Basic")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")

# key -> (label, max length, premium)
TEXT_FIELDS = {
    "name": ("Full name", 100, False),
    "prefix": ("Prefix", 30, True),
    "suffix": ("Suffix", 30, True),
    "pronouns": ("Pronouns", 30, True),
    "title": ("Job title", 100, False),
    "org": ("Company", 100, False),
    "department": ("Department", 100, False),
    "org_reg": ("Company registration number", 50, False),
    "street": ("Street address", 200, True),
    "city": ("City", 100, False),
    "region": ("State / region", 100, True),
    "postal_code": ("Postal code", 20, True),
    "country": ("Country", 100, False),
}
PHONE_FIELDS = {"phone": ("Mobile number", False), "phone_work": ("Work phone", True)}
EMAIL_FIELDS = {"email": ("Email", False), "email2": ("Second email", True)}
# Chat apps: key -> (label, premium, check, address of a chat without the stored value)
CHAT_FIELDS = {"whatsapp": ("WhatsApp", False, validate_whatsapp, "https://wa.me/"),
               "telegram": ("Telegram", True, validate_telegram, "https://t.me/")}
FREE_SOCIALS = ("linkedin",)
# key -> (label, max length, premium)
MULTILINE_FIELDS = {"bio": ("Short bio", 300, False), "about": ("About", 3000, True)}

SKILLS_MAX, SKILL_LIMIT = 30, 40

# Repeatable sections. Field spec: (kind, label, limit, required)
LISTS = {
    "experience": {
        "item": "Position", "max": 20,
        "fields": {
            "title": ("text", "Job title", 100, True),
            "company": ("text", "Company", 100, True),
            "location": ("text", "Location", 100, False),
            "start": ("period", "Start date", 0, False),
            "end": ("period", "End date", 0, False),
            "current": ("bool", "Current position", 0, False),
            "description": ("multiline", "Description", 1000, False),
        },
    },
    "education": {
        "item": "Education", "max": 10,
        "fields": {
            "school": ("text", "School", 150, True),
            "degree": ("text", "Degree", 100, False),
            "field": ("text", "Field of study", 100, False),
            "start": ("year", "Start year", 0, False),
            "end": ("year", "End year", 0, False),
            "description": ("multiline", "Description", 500, False),
        },
    },
    "projects": {
        "item": "Project", "max": 15,
        "fields": {
            "name": ("text", "Project name", 100, True),
            "url": ("url", "Link", 0, False),
            "description": ("multiline", "Description", 500, False),
        },
    },
    "certifications": {
        "item": "Certification", "max": 20,
        "fields": {
            "name": ("text", "Name", 150, True),
            "issuer": ("text", "Issuer", 100, False),
            "year": ("year", "Year", 0, False),
            "url": ("url", "Credential link", 0, False),
        },
    },
    "languages": {
        "item": "Language", "max": 10,
        "fields": {
            "name": ("text", "Language", 50, True),
            "level": ("choice", "Level", 0, False),
        },
    },
    "links": {
        "item": "Link", "max": 10,
        "fields": {
            "label": ("text", "Label", 40, True),
            "url": ("url", "Link", 0, True),
        },
    },
}

PREMIUM_KEYS = frozenset(
    [k for k, v in TEXT_FIELDS.items() if v[2]]
    + [k for k, v in PHONE_FIELDS.items() if v[1]]
    + [k for k, v in EMAIL_FIELDS.items() if v[1]]
    + [k for k, v in CHAT_FIELDS.items() if v[1]]
    + [k for k in SOCIAL_FIELDS if k not in FREE_SOCIALS]
    + [k for k, v in MULTILINE_FIELDS.items() if v[2]]
    + list(LISTS) + ["skills", "accent", "design", "profession"]
)

PERIOD_RE = re.compile(r"^([0-9]{4})(?:-(0[1-9]|1[0-2]))?$")
YEAR_RE = re.compile(r"^[0-9]{4}$")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


# ---------------------------------------------------------------- defaults

def _default(key: str) -> Any:
    if key in LISTS or key == "skills":
        return []
    if key == "accent":
        return DEFAULT_ACCENT
    if key == "design":
        return DEFAULT_DESIGN
    return ""


ALL_KEYS = tuple(list(TEXT_FIELDS) + ["blood_group"] + list(PHONE_FIELDS) + list(CHAT_FIELDS) + list(EMAIL_FIELDS) + ["website"]
                 + list(SOCIAL_FIELDS) + list(MULTILINE_FIELDS) + ["accent", "design", "profession", "skills"] + list(LISTS))


def blank_profile() -> Dict[str, Any]:
    return {key: _default(key) for key in ALL_KEYS}


# -------------------------------------------------------------- validation

def _check_year(path: str, label: str, value: str) -> str:
    if not value:
        return ""
    if not YEAR_RE.match(value) or not 1900 <= int(value) <= dt.date.today().year + 10:
        raise ValidationError("%s must be a year, for example 2021." % label, path)
    return value


def _check_period(path: str, label: str, value: str) -> str:
    if not value:
        return ""
    m = PERIOD_RE.match(value)
    if not m:
        raise ValidationError("%s is not a valid date." % label, path)
    _check_year(path, label, m.group(1))
    return value


def _validate_item(section: str, index: int, spec: Dict, raw: Any) -> Optional[Dict[str, Any]]:
    """Validate one list entry. Returns None for an entirely empty entry."""
    if not isinstance(raw, dict):
        raise ValidationError("%s %d is not valid." % (spec["item"], index + 1), "%s.%d" % (section, index))
    item: Dict[str, Any] = {}
    for key, (kind, label, limit, required) in spec["fields"].items():
        path = "%s.%d.%s" % (section, index, key)
        value = raw.get(key)
        if kind == "bool":
            item[key] = value is True
        elif kind == "multiline":
            item[key] = validate_multiline(path, label, value, limit)
        else:
            item[key] = normalize_text(value)
    if not any(v for k, v in item.items() if spec["fields"][k][0] != "bool"):
        return None

    prefix = "%s %d: " % (spec["item"], index + 1)
    try:
        for key, (kind, label, limit, required) in spec["fields"].items():
            path = "%s.%d.%s" % (section, index, key)
            if kind == "text":
                item[key] = check_text(path, label, item[key], limit, required)
            elif kind == "url":
                item[key] = validate_url(path, label, item[key], required)
            elif kind == "period":
                item[key] = _check_period(path, label, item[key])
            elif kind == "year":
                item[key] = _check_year(path, label, item[key])
            elif kind == "choice" and item[key] and item[key] not in LANGUAGE_LEVELS:
                raise ValidationError("Choose a level from the list.", path)
    except ValidationError as exc:
        raise ValidationError(prefix + exc.message, exc.field)

    if item.get("current"):
        item["end"] = ""
    start, end = item.get("start", ""), item.get("end", "")
    if start and end and end < start:
        raise ValidationError(prefix + "the end date is before the start date.", "%s.%d.end" % (section, index))
    return item


def _validate_list(section: str, raw: Any) -> List[Dict[str, Any]]:
    spec = LISTS[section]
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValidationError("%s is not valid." % section.capitalize(), section)
    items = [it for it in (_validate_item(section, i, spec, r) for i, r in enumerate(raw)) if it]
    if len(items) > spec["max"]:
        raise ValidationError("You can add at most %d entries to %s." % (spec["max"], section), section)
    return items


def _validate_skills(raw: Any) -> List[str]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValidationError("Skills are not valid.", "skills")
    skills: List[str] = []
    seen = set()
    for value in raw:
        skill = check_text("skills", "A skill", normalize_text(value), SKILL_LIMIT, False)
        if skill and skill.lower() not in seen:
            seen.add(skill.lower())
            skills.append(skill)
    if len(skills) > SKILLS_MAX:
        raise ValidationError("You can add at most %d skills." % SKILLS_MAX, "skills")
    return skills


def validate_profile(raw: Any, premium: bool, previous: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Validate and normalise profile content for an owner on the given plan.

    For Basic owners, premium keys in `raw` are ignored and the values stored
    in `previous` are kept instead.
    """
    if not isinstance(raw, dict):
        raise ValidationError("Invalid profile data.")
    out: Dict[str, Any] = {}
    allowed = lambda key: premium or key not in PREMIUM_KEYS  # noqa: E731

    for key, (label, limit, _) in TEXT_FIELDS.items():
        if allowed(key):
            out[key] = check_text(key, label, normalize_text(raw.get(key)), limit, key == "name")
    blood = normalize_text(raw.get("blood_group")).upper()
    if blood and blood not in BLOOD_GROUPS:
        raise ValidationError("Choose a blood group from the list.", "blood_group")
    out["blood_group"] = blood
    for key, (label, _) in PHONE_FIELDS.items():
        if allowed(key):
            out[key] = validate_phone(key, label, normalize_text(raw.get(key)), False)
    for key, (_, _, check, _) in CHAT_FIELDS.items():
        if allowed(key):
            out[key] = check(key, normalize_text(raw.get(key)))
    for key, (label, _) in EMAIL_FIELDS.items():
        if allowed(key):
            out[key] = validate_email(key, label, normalize_text(raw.get(key)))
    out["website"] = validate_url("website", "Website", normalize_text(raw.get("website")))
    for key in SOCIAL_FIELDS:
        if allowed(key):
            out[key] = validate_social(key, normalize_text(raw.get(key)))
    for key, (label, limit, _) in MULTILINE_FIELDS.items():
        if allowed(key):
            out[key] = validate_multiline(key, label, raw.get(key), limit)

    if premium:
        accent = raw.get("accent") or DEFAULT_ACCENT
        if accent not in ACCENTS:
            raise ValidationError("Choose a colour theme from the list.", "accent")
        out["accent"] = accent
        design = raw.get("design") or DEFAULT_DESIGN
        if not isinstance(design, str) or design not in DESIGNS:
            raise ValidationError("Choose a design from the list.", "design")
        out["design"] = design
        profession = raw.get("profession") or ""
        if not isinstance(profession, str) or (profession and profession not in PROFESSIONS):
            raise ValidationError("Choose a profession from the list.", "profession")
        out["profession"] = profession
        out["skills"] = _validate_skills(raw.get("skills"))
        for section in LISTS:
            out[section] = _validate_list(section, raw.get(section))
    else:
        previous = previous or {}
        for key in PREMIUM_KEYS:
            out[key] = previous.get(key, _default(key))
    return out


def visible_profile(data: Dict[str, Any], premium: bool) -> Dict[str, Any]:
    """The content shown publicly: premium keys are hidden for Basic owners."""
    out = blank_profile()
    for key in ALL_KEYS:
        if key in data and (premium or key not in PREMIUM_KEYS):
            out[key] = data[key]
    if out["accent"] not in ACCENTS:
        out["accent"] = DEFAULT_ACCENT
    if out["design"] not in DESIGNS:
        out["design"] = DEFAULT_DESIGN
    if out["profession"] not in PROFESSIONS:
        out["profession"] = ""
    return out


# ------------------------------------------------------------ presentation

def initials(name: str) -> str:
    parts = [p for p in (name or "").split() if p]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def display_url(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url or "", flags=re.I).rstrip("/")


def format_period(value: str) -> str:
    m = PERIOD_RE.match(value or "")
    if not m:
        return value or ""
    return "%s %s" % (MONTHS[int(m.group(2)) - 1], m.group(1)) if m.group(2) else m.group(1)


def _range(start: str, end: str, current: bool = False) -> str:
    a, b = format_period(start), ("Present" if current else format_period(end))
    if a and b:
        return a if a == b else "%s – %s" % (a, b)
    return a or b


def _paragraphs(text: str) -> List[str]:
    return [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def full_address(d: Dict[str, Any]) -> str:
    return ", ".join(x for x in (d.get("street"), d.get("city"), d.get("region"),
                                  d.get("postal_code"), d.get("country")) if x)


def chats(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The chat apps of a profile, with links that open a chat."""
    return [{"icon": key, "label": label, "value": d[key] if key == "whatsapp" else "@" + d[key],
             "href": address + d[key].lstrip("+"), "external": True}
            for key, (label, _, _, address) in CHAT_FIELDS.items() if d.get(key)]


def quick_actions(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The tiles under the Save button. Three and Share fit beside each other on a phone; the rest is in the Contact list."""
    tiles = []
    if d["phone"]:
        tiles.append({"icon": "phone", "label": "Call", "href": "tel:" + re.sub(r"[^0-9+]", "", d["phone"])})
    tiles += chats(d)
    email = d["email"] or d["email2"]
    if email:
        tiles.append({"icon": "mail", "label": "Email", "href": "mailto:" + email})
    if d["website"]:
        tiles.append({"icon": "globe", "label": "Website", "href": d["website"], "external": True})
    return tiles[:3]


def present(d: Dict[str, Any]) -> Dict[str, Any]:
    """A display-ready view of visible profile content (for the profile page)."""
    contacts = []
    if d["phone"]:
        contacts.append({"icon": "phone", "label": "Mobile", "value": d["phone"],
                         "href": "tel:" + re.sub(r"[^0-9+]", "", d["phone"])})
    if d["phone_work"]:
        contacts.append({"icon": "phone", "label": "Work", "value": d["phone_work"],
                         "href": "tel:" + re.sub(r"[^0-9+]", "", d["phone_work"])})
    contacts += chats(d)
    for key, label in (("email", "Email"), ("email2", "Email")):
        if d[key]:
            contacts.append({"icon": "mail", "label": label, "value": d[key], "href": "mailto:" + d[key]})
    if d["website"]:
        contacts.append({"icon": "globe", "label": "Website", "value": display_url(d["website"]),
                         "href": d["website"], "external": True})
    address = full_address(d)
    if address and (d["street"] or d["postal_code"]):
        contacts.append({"icon": "map-pin", "label": "Address", "value": address, "external": True,
                         "href": "https://www.google.com/maps/search/?api=1&query=" + quote(address)})

    location = ", ".join(x for x in (d["city"], d["region"], d["country"]) if x)
    name = d["name"]
    display_name = " ".join(x for x in (d["prefix"], name) if x) + (", " + d["suffix"] if d["suffix"] else "")
    company = " · ".join(x for x in (d["org"], d["department"]) if x)

    return {
        "name": name,
        "display_name": display_name,
        "initials": initials(name),
        "pronouns": d["pronouns"],
        "title": d["title"],
        "company": company,
        "org_reg": d.get("org_reg", ""),
        "location": location,
        "blood_group": d.get("blood_group", ""),
        "bio": d["bio"],
        "about": _paragraphs(d["about"]),
        "accent": d["accent"],
        "design": d["design"],
        "profession": d.get("profession", ""),
        "contacts": contacts,
        "quick": quick_actions(d),
        "phone_href": contacts[0]["href"] if d["phone"] else "",
        "socials": [{"key": k, "label": label, "url": d[k], "handle": display_url(d[k])}
                    for k, (label, _, _) in SOCIAL_FIELDS.items() if d.get(k)],
        "experience": [dict(e, period=_range(e["start"], e["end"], e["current"]),
                            paragraphs=_paragraphs(e["description"])) for e in d["experience"]],
        "education": [dict(e, period=_range(e["start"], e["end"]),
                           subtitle=", ".join(x for x in (e["degree"], e["field"]) if x)) for e in d["education"]],
        "skills": d["skills"],
        "projects": [dict(p, host=display_url(p["url"])) for p in d["projects"]],
        "certifications": d["certifications"],
        "languages": d["languages"],
        "links": [dict(link, host=display_url(link["url"])) for link in d["links"]],
    }


# ------------------------------------------------------------------- vCard

def profile_vcard(d: Dict[str, Any], photo: Optional[bytes], profile_url: str) -> str:
    """vCard 3.0 for visible profile content. The profile link is left out: contact apps would
    show it as the person's website. It only makes the UID stable."""
    contact = {k: d.get(k) or "" for k in ALL_KEYS if isinstance(d.get(k), str)}
    contact["note"] = d.get("bio") or ""
    extra = [(c["label"], c["href"]) for c in chats(d)] + [(link["label"], link["url"]) for link in d.get("links", [])]
    uid = str(uuid.uuid5(uuid.NAMESPACE_URL, profile_url))
    photo_b64 = base64.b64encode(photo).decode("ascii") if photo else None
    return build_vcard(contact, uid, photo_b64, extra)
