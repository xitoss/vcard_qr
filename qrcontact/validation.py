"""Contact field validation.

The same rules are applied in the browser (web/assets/js/validation.js) for
instant feedback; this module is the authority. Keep both in sync.
"""

import re
import unicodedata
from typing import Dict

LIMITS = {"name": 100, "org": 100, "title": 100, "phone": 30, "email": 254}

WHITESPACE_RE = re.compile("[ \t\r\n\u00a0\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+")
# Control characters, invisible formatting and bidi overrides (spoofing).
# Zero-width (non-)joiners U+200C/U+200D are allowed: some scripts need them.
FORBIDDEN_RE = re.compile(
    "[\u0000-\u001f\u007f-\u009f\u200b\u200e\u200f\u202a-\u202e"
    "\u2060-\u206f\ufeff\ufff9-\ufffb]"
)
PHONE_RE = re.compile(r"^\+?[0-9 ().\-]+$")
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


class ValidationError(Exception):
    """A user-facing validation error, optionally tied to a form field."""

    def __init__(self, message: str, field: str = ""):
        super().__init__(message)
        self.message = message
        self.field = field


def normalize_text(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("A field has an invalid type.")
    value = unicodedata.normalize("NFC", value)
    return WHITESPACE_RE.sub(" ", value).strip()


def check_text(field: str, label: str, value: str, required: bool) -> str:
    if not value:
        if required:
            raise ValidationError("%s is required." % label, field)
        return ""
    if FORBIDDEN_RE.search(value):
        raise ValidationError("%s contains characters that are not allowed." % label, field)
    if len(value) > LIMITS[field]:
        raise ValidationError("%s must be at most %d characters." % (label, LIMITS[field]), field)
    return value


def validate_phone(value: str) -> str:
    value = check_text("phone", "Contact number", value, True)
    if not PHONE_RE.match(value):
        raise ValidationError(
            "Contact number may only contain digits, spaces, a leading +, "
            "and the characters ( ) - .", "phone")
    digits = sum(ch.isdigit() for ch in value)
    if digits < 7 or digits > 15:
        raise ValidationError("Contact number must contain between 7 and 15 digits.", "phone")
    return value


def validate_email(value: str) -> str:
    value = check_text("email", "Email address", value, False)
    if value and not EMAIL_RE.match(value):
        raise ValidationError("Email address is not valid.", "email")
    return value


def validate_contact(data: Dict) -> Dict[str, str]:
    """Validate and normalise the text fields of a submission."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request.")
    return {
        "name": check_text("name", "Full name", normalize_text(data.get("name")), True),
        "phone": validate_phone(normalize_text(data.get("phone"))),
        "email": validate_email(normalize_text(data.get("email"))),
        "org": check_text("org", "Organization", normalize_text(data.get("org")), False),
        "title": check_text("title", "Position", normalize_text(data.get("title")), False),
    }
