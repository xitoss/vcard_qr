"""Profile photo verification and re-encoding.

The browser already crops and compresses the photo, but nothing from the
client is trusted: the image is decoded and re-encoded with Pillow, which
proves it is a real image and strips EXIF/GPS metadata and any appended data.

Image.open always gets an explicit list of formats. Without it, Pillow tries
every parser it has (dozens, some with a history of security bugs) on the file.
"""

import base64
import binascii
import io
import re
from typing import Any, Optional, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from .validation import ValidationError

MAX_B64_CHARS = 400_000          # ~300 KB JPEG upload
MIN_DIMENSION = 32
MAX_DIMENSION = 1024
MAX_OUTPUT_BYTES = 160_000
QUALITIES = (88, 82, 75, 68, 60)
PHOTO_FORMATS = ("JPEG",)
LOGO_FORMATS = ("PNG", "JPEG", "WEBP")

MAX_LOGO_SOURCE_PIXELS = 4096 * 4096
Image.MAX_IMAGE_PIXELS = MAX_LOGO_SOURCE_PIXELS     # decompression-bomb guard (photos are checked more strictly)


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
        with Image.open(io.BytesIO(raw), formats=PHOTO_FORMATS) as img:
            if img.format not in PHOTO_FORMATS:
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


CONTACT_PHOTO_BYTES = 14_900      # under 20 KB once base64-encoded in a vCard
CONTACT_PHOTO_STEPS = ((320, 82), (320, 70), (240, 72), (240, 58), (160, 60), (96, 50))     # (pixels, quality)


def contact_photo(jpeg: bytes) -> bytes:
    """A stored profile photo, made small enough for a contact file."""
    if len(jpeg) <= CONTACT_PHOTO_BYTES:
        return jpeg
    out = jpeg
    with Image.open(io.BytesIO(jpeg), formats=PHOTO_FORMATS) as img:
        full = img.convert("RGB")
    for size, quality in CONTACT_PHOTO_STEPS:
        small = full.copy()
        small.thumbnail((size, size), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        small.save(buf, "JPEG", quality=quality, optimize=True)
        out = buf.getvalue()
        if len(out) <= CONTACT_PHOTO_BYTES:
            break
    return out


# ------------------------------------------------------------------ logos

LOGO_MAX_INPUT = 700_000          # characters of the data URL / base64 (~500 KB image)
LOGO_RE = re.compile(r"^(?:data:image/(?:png|jpeg|webp);base64,)?([A-Za-z0-9+/=\s]+)$")


def process_logo(value: Any, field: str = "logo", max_px: int = 400, max_bytes: int = 200_000,
                 label: str = "The logo", trim: bool = True) -> bytes:
    """A PNG/JPEG/WebP logo (data URL or base64) -> clean PNG bytes.

    Re-encoded with Pillow (keeps transparency, drops metadata), scaled to at
    most max_px on its longest side, and, with trim, cropped to its visible
    content so logos with wide transparent margins line up with the others.
    """
    if not isinstance(value, str) or not value or len(value) > LOGO_MAX_INPUT:
        raise ValidationError("%s is too large or missing." % label, field)
    match = LOGO_RE.match(value)
    if not match:
        raise ValidationError("%s must be a PNG, JPG or WebP image." % label, field)
    try:
        raw = base64.b64decode("".join(match.group(1).split()), validate=True)
    except (binascii.Error, ValueError):
        raise ValidationError("%s data is corrupted." % label, field)
    return logo_from_bytes(raw, field, max_px, max_bytes, label, trim)


def logo_from_bytes(raw: bytes, field: str = "logo", max_px: int = 400, max_bytes: int = 200_000,
                    label: str = "The logo", trim: bool = True) -> bytes:
    """The image file itself (see process_logo) -> clean PNG bytes."""
    try:
        with Image.open(io.BytesIO(raw), formats=LOGO_FORMATS) as img:
            if img.format not in LOGO_FORMATS:
                raise ValidationError("%s must be a PNG, JPG or WebP image." % label, field)
            if img.width * img.height > MAX_LOGO_SOURCE_PIXELS:
                raise ValidationError("%s has too many pixels." % label, field)
            img.load()
            clean = img.convert("RGBA")
    except ValidationError:
        raise
    except UnidentifiedImageError:
        raise ValidationError("%s must be a PNG, JPG or WebP image." % label, field)
    except Exception:
        raise ValidationError("%s could not be read." % label, field)
    if trim:
        box = clean.getchannel("A").getbbox()
        if not box:
            raise ValidationError("%s is empty (fully transparent)." % label, field)
        clean = clean.crop(box)
    if min(clean.size) < 8:
        raise ValidationError("%s is too small." % label, field)
    clean.thumbnail((max_px, max_px), Image.LANCZOS)
    out = io.BytesIO()
    clean.save(out, "PNG", optimize=True)
    data = out.getvalue()
    if len(data) > max_bytes:
        raise ValidationError("%s is too detailed. Try a simpler or smaller image." % label, field)
    return data


AVATAR_PX = 256
AVATAR_MAX_BYTES = 60_000


def process_avatar(value: Any) -> bytes:
    """The account picture (data URL or base64 of a PNG, JPG or WebP) -> a clean square JPEG of 256 x 256."""
    label, field = "The picture", "picture"
    if not isinstance(value, str) or not value or len(value) > LOGO_MAX_INPUT:
        raise ValidationError("%s is too large or missing." % label, field)
    match = LOGO_RE.match(value)
    if not match:
        raise ValidationError("%s must be a PNG, JPG or WebP image." % label, field)
    try:
        raw = base64.b64decode("".join(match.group(1).split()), validate=True)
        with Image.open(io.BytesIO(raw), formats=LOGO_FORMATS) as img:
            if img.format not in LOGO_FORMATS or img.width * img.height > MAX_LOGO_SOURCE_PIXELS:
                raise ValidationError("%s must be a PNG, JPG or WebP image of normal size." % label, field)
            img.load()
            rgba = img.convert("RGBA")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("%s could not be read." % label, field)
    if min(rgba.size) < MIN_DIMENSION:
        raise ValidationError("%s is too small." % label, field)
    side = min(rgba.size)                       # the middle square
    left, top = (rgba.width - side) // 2, (rgba.height - side) // 2
    rgba = rgba.crop((left, top, left + side, top + side)).resize((AVATAR_PX, AVATAR_PX), Image.LANCZOS)
    clean = Image.new("RGB", rgba.size, (255, 255, 255))
    clean.paste(rgba, mask=rgba.getchannel("A"))
    out = b""
    for quality in QUALITIES:
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=quality, optimize=True)
        out = buf.getvalue()
        if len(out) <= AVATAR_MAX_BYTES:
            break
    return out


COVER_MAX_PX = (1600, 900)
COVER_MAX_BYTES = 350_000


def process_cover(value: Any) -> bytes:
    """An event's cover picture (data URL or base64 of a PNG, JPG or WebP) -> a clean JPEG of at most 1600 x 900."""
    return _clean_jpeg(value, "The cover picture", "cover", COVER_MAX_PX, COVER_MAX_BYTES)


INVITE_PHOTO_MAX_PX = (1600, 1600)
INVITE_PHOTO_MAX_BYTES = 400_000
INVITE_PHOTO_MAX_INPUT = 1_000_000       # characters of the data URL; requests are at most 1 MB


def process_invite_photo(value: Any) -> bytes:
    """A photo for an invitation (data URL or base64 of a PNG, JPG or WebP) -> a clean JPEG, at most 1600 px on its longest side."""
    return _clean_jpeg(value, "The photo", "photo", INVITE_PHOTO_MAX_PX, INVITE_PHOTO_MAX_BYTES, INVITE_PHOTO_MAX_INPUT)


def _clean_jpeg(value: Any, label: str, field: str, max_px: Tuple[int, int], max_bytes: int,
                max_input: int = LOGO_MAX_INPUT) -> bytes:
    """Read a PNG, JPG or WebP, drop its metadata and transparency, shrink it to fit max_px, and save a JPEG under max_bytes."""
    if not isinstance(value, str) or not value or len(value) > max_input:
        raise ValidationError("%s is too large or missing." % label, field)
    match = LOGO_RE.match(value)
    if not match:
        raise ValidationError("%s must be a PNG, JPG or WebP image." % label, field)
    try:
        raw = base64.b64decode("".join(match.group(1).split()), validate=True)
        with Image.open(io.BytesIO(raw), formats=LOGO_FORMATS) as img:
            if img.format not in LOGO_FORMATS or img.width * img.height > MAX_LOGO_SOURCE_PIXELS:
                raise ValidationError("%s must be a PNG, JPG or WebP image of normal size." % label, field)
            img.load()
            rgba = ImageOps.exif_transpose(img).convert("RGBA")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("%s could not be read." % label, field)
    if min(rgba.size) < 64:
        raise ValidationError("%s is too small." % label, field)
    clean = Image.new("RGB", rgba.size, (255, 255, 255))
    clean.paste(rgba, mask=rgba.getchannel("A"))
    clean.thumbnail(max_px, Image.LANCZOS)
    for quality in QUALITIES:
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
        if buf.tell() <= max_bytes:
            return buf.getvalue()
    raise ValidationError("%s is too detailed. Try a simpler or smaller picture." % label, field)
