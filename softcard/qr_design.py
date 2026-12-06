"""QR code design of a profile (Premium): validation and the logo clean-up.

The design is drawn in the browser by web/assets/js/qr-style.js; the values
and shape names here must match its DEFAULT and SHAPES. The logo arrives as a
data URL; it is decoded and re-encoded with Pillow (at most LOGO_PX on its
longest side) so only a clean PNG is ever stored and served.
"""

import base64
import binascii
import io
import re
from typing import Any, Dict

from PIL import Image

from .validation import ValidationError

DEFAULT: Dict[str, str] = {"fg": "#000000", "bg": "#ffffff", "eye": "#000000", "body": "square",
                           "frame": "square", "ball": "square", "logo": "", "logo_size": "m"}
SHAPES = {
    "body": ("square", "dots", "rounded", "fluid", "diamond", "classy"),
    "frame": ("square", "rounded", "circle", "leaf", "soft"),
    "ball": ("square", "rounded", "circle", "leaf", "diamond"),
}
LOGO_SIZES = ("s", "m", "l")
LOGO_PX = 256
LOGO_MAX_B64 = 400_000             # ~300 KB upload
LOGO_MAX_BYTES = 150_000           # stored PNG
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DATA_URL_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)$")


def clean_logo(value: Any) -> str:
    """Data URL of any PNG/JPEG/WebP image -> data URL of a clean PNG ("" for none)."""
    if not value:
        return ""
    if not isinstance(value, str) or len(value) > LOGO_MAX_B64:
        raise ValidationError("The logo is too large.", "logo")
    match = DATA_URL_RE.match(value)
    if not match:
        raise ValidationError("The logo must be a PNG, JPG or WebP image.", "logo")
    try:
        raw = base64.b64decode("".join(match.group(2).split()), validate=True)
    except (binascii.Error, ValueError):
        raise ValidationError("The logo data is corrupted.", "logo")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format not in ("PNG", "JPEG", "WEBP"):
                raise ValidationError("The logo must be a PNG, JPG or WebP image.", "logo")
            if img.width * img.height > 4096 * 4096:
                raise ValidationError("The logo is too large.", "logo")
            img.load()
            clean = img.convert("RGBA")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("The logo could not be read.", "logo")
    clean.thumbnail((LOGO_PX, LOGO_PX))
    out = io.BytesIO()
    clean.save(out, "PNG", optimize=True)
    data = out.getvalue()
    if len(data) > LOGO_MAX_BYTES:
        raise ValidationError("This logo is too detailed. Try a simpler or smaller image.", "logo")
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def validate_design(body: Any) -> Dict[str, str]:
    """Checked design; values equal to the default are left out (an empty dict is the plain code)."""
    if not isinstance(body, dict):
        raise ValidationError("The QR design is not valid.", "design")
    out: Dict[str, str] = {}
    for key in ("fg", "bg", "eye"):
        value = body.get(key) or DEFAULT[key]
        if not isinstance(value, str) or not HEX_RE.match(value):
            raise ValidationError("Choose a valid colour.", key)
        out[key] = value.lower()
    for key, allowed in SHAPES.items():
        value = body.get(key) or DEFAULT[key]
        if value not in allowed:
            raise ValidationError("Choose one of the shapes shown.", key)
        out[key] = value
    size = body.get("logo_size") or DEFAULT["logo_size"]
    if size not in LOGO_SIZES:
        raise ValidationError("Choose a logo size.", "logo_size")
    out["logo_size"] = size
    out["logo"] = clean_logo(body.get("logo"))
    return {k: v for k, v in out.items() if v != DEFAULT[k]}


def effective_design(row: Dict[str, Any]) -> Dict[str, str]:
    """The design to draw: the saved one while the profile is Premium, else the plain code."""
    design = row.get("qr_design") or {}
    return dict(design) if row.get("premium") and design else {}
