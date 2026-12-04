"""Profile photo verification and re-encoding.

The browser already crops and compresses the photo, but nothing from the
client is trusted: the image is decoded and re-encoded with Pillow, which
proves it is a real image and strips EXIF/GPS metadata and any appended data.
"""

import base64
import binascii
import io
from typing import Optional

from PIL import Image

from .validation import ValidationError

MAX_B64_CHARS = 400_000          # ~300 KB JPEG upload
MIN_DIMENSION = 32
MAX_DIMENSION = 1024
MAX_OUTPUT_BYTES = 160_000
QUALITIES = (88, 82, 75, 68, 60)

Image.MAX_IMAGE_PIXELS = MAX_DIMENSION * MAX_DIMENSION


def process_photo(b64: Optional[str]) -> Optional[bytes]:
    """Return clean JPEG bytes, or None when no photo was sent."""
    if not b64:
        return None
    if not isinstance(b64, str):
        raise ValidationError("The profile photo is not valid.", "photo")
    b64 = "".join(b64.split())
    if b64.startswith("data:"):
        b64 = b64.split(",", 1)[-1]
    if len(b64) > MAX_B64_CHARS:
        raise ValidationError("The profile photo is too large.", "photo")
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise ValidationError("The profile photo data is corrupted.", "photo")
    if raw[:3] != b"\xff\xd8\xff":
        raise ValidationError("The profile photo must be a JPEG image.", "photo")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format != "JPEG":
                raise ValidationError("The profile photo must be a JPEG image.", "photo")
            width, height = img.size
            if not (MIN_DIMENSION <= width <= MAX_DIMENSION and MIN_DIMENSION <= height <= MAX_DIMENSION):
                raise ValidationError("The profile photo has unsupported dimensions.", "photo")
            img.load()
            clean = img.convert("RGB")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("The profile photo could not be decoded.", "photo")

    out = b""
    for quality in QUALITIES:
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=quality, optimize=True)
        out = buf.getvalue()
        if len(out) <= MAX_OUTPUT_BYTES:
            break
    return out
