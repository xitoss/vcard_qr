"""Custom profile addresses (Premium): /p/jane-doe.

Every profile also keeps its permanent address, the random slug that is in its
QR code. The two can't be mixed up: new slugs always contain a digit, and a
custom address that looks like such a slug is refused (looks_like_slug). Slugs
from before that rule can be letters only; repo.set_address() checks those.

That an address belongs to one profile only is guaranteed by the primary key of
profile_addresses, not by checking first.
"""

import re
from typing import Any

from .validation import ValidationError

MIN_LENGTH, MAX_LENGTH = 3, 30
ADDRESS_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alike characters
SLUG_LENGTH = 8
GRACE_DAYS = 30               # how long addresses keep working after the owner's Premium ended
EARLIER_KEPT = 3              # how many earlier addresses of a profile still lead to it

# Names people could take for Softcard itself, and the example on the home page.
RESERVED = frozenset("""
    abuse account admin administrator api billing contact-us demo2026 help helpdesk legal login mail moderator
    official paddle payment payments postmaster premium privacy register root security staff support system team
    terms verify webmaster www
""".split())


def looks_like_slug(address: str) -> bool:
    return (len(address) == SLUG_LENGTH and set(address) <= set(SLUG_ALPHABET)
            and any(c.isdigit() for c in address))


def validate_address(value: Any) -> str:
    """What the owner typed -> "jane-doe". Raises ValidationError."""
    def error(message: str) -> ValidationError:
        return ValidationError(message, "address")

    text = re.sub(r"[\s_]+", "-", value.strip().lower()) if isinstance(value, str) else ""
    if not text:
        raise error("Enter an address, for example your-name.")
    if not re.match(r"^[a-z0-9-]+$", text):
        raise error("Use only the letters a to z, numbers and hyphens, for example your-name.")
    if not ADDRESS_RE.match(text):
        raise error("Use hyphens only between letters or numbers, one at a time.")
    if not MIN_LENGTH <= len(text) <= MAX_LENGTH:
        raise error("An address has %d to %d characters." % (MIN_LENGTH, MAX_LENGTH))
    if text in RESERVED or "softcard" in text.replace("-", ""):
        raise error("This address is reserved. Please choose another one.")
    if looks_like_slug(text):
        raise error("This looks like one of our automatic addresses. Add a hyphen or another character.")
    return text
