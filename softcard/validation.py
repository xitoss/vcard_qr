"""Field validation primitives, shared by profiles (profile_schema.py) and
the legacy anonymous cards (validate_contact). The server is the authority:
the browser only adds maxlength/required hints for instant feedback.
"""

import datetime as dt
import re
import unicodedata
from typing import Dict
from urllib.parse import quote

# Plain text fields: key -> (label, max length, required)
TEXT_FIELDS = {
    "name": ("Full name", 100, True),
    "prefix": ("Name prefix", 30, False),
    "suffix": ("Name suffix", 30, False),
    "nickname": ("Nickname", 60, False),
    "org": ("Organization", 100, False),
    "department": ("Department", 100, False),
    "title": ("Job title", 100, False),
    "street": ("Street address", 200, False),
    "city": ("City", 100, False),
    "region": ("State / region", 100, False),
    "postal_code": ("Postal code", 20, False),
    "country": ("Country", 100, False),
}
# Phone fields: key -> (label, required)
PHONE_FIELDS = {
    "phone": ("Mobile number", True),
    "phone_work": ("Work phone", False),
    "phone_home": ("Home phone", False),
    "fax": ("Fax", False),
}
EMAIL_FIELDS = {"email": "Email address", "email2": "Second email"}
# Social profiles: key -> (label, URL prefix for a bare username, known host)
SOCIAL_FIELDS = {
    "linkedin": ("LinkedIn", "https://www.linkedin.com/in/", "linkedin.com"),
    "facebook": ("Facebook", "https://www.facebook.com/", "facebook.com"),
    "instagram": ("Instagram", "https://www.instagram.com/", "instagram.com"),
    "x": ("X", "https://x.com/", "x.com"),
    "youtube": ("YouTube", "https://www.youtube.com/@", "youtube.com"),
    "tiktok": ("TikTok", "https://www.tiktok.com/@", "tiktok.com"),
    "github": ("GitHub", "https://github.com/", "github.com"),
}
NOTE_LIMIT = 500
URL_LIMIT = 300

ALL_FIELDS = (list(TEXT_FIELDS) + list(PHONE_FIELDS) + list(EMAIL_FIELDS)
              + ["website"] + list(SOCIAL_FIELDS) + ["birthday", "note"])

WHITESPACE_RE = re.compile("[ \t\r\n  -     　]+")
INLINE_SPACE_RE = re.compile("[ \t  -   　]+")
# Control characters, invisible formatting and bidi overrides (spoofing).
# Zero-width (non-)joiners U+200C/U+200D are allowed: some scripts need them.
FORBIDDEN_RE = re.compile(
    "[\u0000-\u001f\u007f-\u009f​‎‏‪-‮"
    "⁠-⁯﻿￹-￻]"
)
PHONE_RE = re.compile(r"^\+?[0-9 ().\-]+$")
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
URL_RE = re.compile(r"^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*"
                    r"\.[A-Za-z]{2,}(?::[0-9]{1,5})?(?:[/?#][^\s<>\"'\\`]*)?$")
HANDLE_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
TELEGRAM_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
BIRTHDAY_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


class ValidationError(Exception):
    """A user-facing validation error, optionally tied to a form field."""

    def __init__(self, message: str, field: str = ""):
        super().__init__(message)
        self.message = message
        self.field = field


def _str(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("A field has an invalid type.")
    return unicodedata.normalize("NFC", value)


def normalize_text(value) -> str:
    return WHITESPACE_RE.sub(" ", _str(value)).strip()


def check_text(field: str, label: str, value: str, limit: int, required: bool) -> str:
    if not value:
        if required:
            raise ValidationError("%s is required." % label, field)
        return ""
    if FORBIDDEN_RE.search(value):
        raise ValidationError("%s contains characters that are not allowed." % label, field)
    if len(value) > limit:
        raise ValidationError("%s must be at most %d characters." % (label, limit), field)
    return value


def validate_phone(field: str, label: str, value: str, required: bool) -> str:
    value = check_text(field, label, value, 30, required)
    if not value:
        return ""
    if not PHONE_RE.match(value):
        raise ValidationError(
            "%s may only contain digits, spaces, a leading +, and the characters ( ) - ." % label, field)
    digits = sum(ch.isdigit() for ch in value)
    if digits < 7 or digits > 15:
        raise ValidationError("%s must contain between 7 and 15 digits." % label, field)
    return value


def validate_email(field: str, label: str, value: str) -> str:
    value = check_text(field, label, value, 254, False)
    if value and not EMAIL_RE.match(value):
        raise ValidationError("%s is not valid (for example name@example.com)." % label, field)
    return value


def _finish_url(field: str, label: str, url: str) -> str:
    url = url.replace(";", "%3B").replace(",", "%2C")
    if len(url) > URL_LIMIT or not URL_RE.match(url):
        raise ValidationError("%s is not a valid web address." % label, field)
    return url


def validate_website(value: str) -> str:
    value = check_text("website", "Website", value, URL_LIMIT, False)
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    return _finish_url("website", "Website", value)


def validate_url(field: str, label: str, value: str, required: bool = False) -> str:
    """A web address; "example.com" becomes "https://example.com"."""
    value = check_text(field, label, value, URL_LIMIT, required)
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    return _finish_url(field, label, value)


def validate_whatsapp(field: str, value: str) -> str:
    """A number with its country code, or a wa.me link -> "+8801712345678"."""
    value = check_text(field, "WhatsApp", value, URL_LIMIT, False)
    if not value:
        return ""
    link = re.match(r"^(?:https?://)?(?:wa\.me/|(?:api|web)\.whatsapp\.com/send/?\?(?:[^#]*&)?phone=)(?:\+|%2B)?([0-9]+)(?:[/?&#]|$)",
                    value, re.I)
    if link:
        digits = link.group(1)
    else:
        if not PHONE_RE.match(value):
            raise ValidationError("WhatsApp: enter a phone number, or a wa.me link.", field)
        digits = re.sub(r"[^0-9]", "", value)
        if digits.startswith("00"):
            digits = digits[2:]
        elif not value.startswith("+"):
            digits = ""
    if not digits or digits.startswith("0"):
        raise ValidationError("WhatsApp: start with + and the country code, for example +880 17… instead of 017….", field)
    if not 8 <= len(digits) <= 15:
        raise ValidationError("WhatsApp: enter the whole number with its country code.", field)
    return "+" + digits


def validate_telegram(field: str, value: str) -> str:
    """A username or a t.me link -> "username"."""
    value = check_text(field, "Telegram", value, URL_LIMIT, False)
    if not value:
        return ""
    name = re.sub(r"^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/", "", value, flags=re.I).lstrip("@")
    name = re.split(r"[/?#]", name)[0]
    if not TELEGRAM_RE.match(name):
        raise ValidationError("Telegram: enter your username, for example @username. You can set one in Telegram under "
                              "Settings.", field)
    return name


def validate_multiline(field: str, label: str, value, limit: int, required: bool = False) -> str:
    """Multi-line text: spaces collapsed per line, at most one blank line in a row."""
    text = _str(value).replace("\r\n", "\n").replace("\r", "\n")
    lines = [INLINE_SPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if not text:
        if required:
            raise ValidationError("%s is required." % label, field)
        return ""
    if FORBIDDEN_RE.search(text.replace("\n", " ")):
        raise ValidationError("%s contains characters that are not allowed." % label, field)
    if len(text) > limit:
        raise ValidationError("%s must be at most %d characters." % (label, limit), field)
    return text


def validate_social(field: str, value: str) -> str:
    label, prefix, host = SOCIAL_FIELDS[field]
    value = check_text(field, label, value, URL_LIMIT, False)
    if not value:
        return ""
    if re.match(r"^https?://", value, re.I):
        return _finish_url(field, label, value)
    if re.match(r"^(www\.|m\.)?" + re.escape(host) + r"/", value, re.I):
        return _finish_url(field, label, "https://" + value)
    handle = value.lstrip("@")
    if field == "linkedin" and handle.lower().startswith("in/"):
        handle = handle[3:]
    if not HANDLE_RE.match(handle):
        raise ValidationError("%s: enter a username or a full link." % label, field)
    return _finish_url(field, label, prefix + quote(handle))


def validate_birthday(value: str) -> str:
    if not value:
        return ""
    m = BIRTHDAY_RE.match(value)
    try:
        if not m:
            raise ValueError
        day = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        raise ValidationError("Birthday is not a valid date.", "birthday")
    if day.year < 1900 or day > dt.date.today():
        raise ValidationError("Birthday is not a valid date.", "birthday")
    return value


def validate_note(value) -> str:
    return validate_multiline("note", "Note", value, NOTE_LIMIT)


def validate_contact(data: Dict) -> Dict[str, str]:
    """Validate and normalise every contact field. Missing fields become ''."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request.")
    out: Dict[str, str] = {}
    for key, (label, limit, required) in TEXT_FIELDS.items():
        out[key] = check_text(key, label, normalize_text(data.get(key)), limit, required)
        if key == "name":
            out["phone"] = validate_phone("phone", "Mobile number", normalize_text(data.get("phone")), True)
    for key, (label, required) in PHONE_FIELDS.items():
        if key != "phone":
            out[key] = validate_phone(key, label, normalize_text(data.get(key)), required)
    for key, label in EMAIL_FIELDS.items():
        out[key] = validate_email(key, label, normalize_text(data.get(key)))
    out["website"] = validate_website(normalize_text(data.get("website")))
    for key in SOCIAL_FIELDS:
        out[key] = validate_social(key, normalize_text(data.get(key)))
    out["birthday"] = validate_birthday(normalize_text(data.get("birthday")))
    out["note"] = validate_note(data.get("note"))
    return out
