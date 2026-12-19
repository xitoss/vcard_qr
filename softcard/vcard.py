"""vCard 3.0 (RFC 2425 / RFC 2426) builder and reader.

Only properties that iOS and Android contact apps actually display are
written. Social profiles use grouped URL properties with an Apple
"X-ABLabel" (iOS shows the label, Android shows the link as a website).
"""

import datetime as dt
import re
import unicodedata
from typing import Dict, Iterable, List, Optional, Tuple

from .validation import SOCIAL_FIELDS

PRODID = "-//Softcard//EN"


def file_slug(name: str) -> str:
    """An ASCII file name stem for a downloaded vCard."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_name).strip("-")[:60]
    return slug or "contact"


def escape_text(value: str) -> str:
    return (value.replace("\\", "\\\\")
                 .replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")
                 .replace(";", "\\;").replace(",", "\\,"))


def unescape_text(value: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def split_structured(value: str) -> List[str]:
    """Split a structured value (N, ORG, ADR) on unescaped semicolons."""
    return [unescape_text(p) for p in re.split(r"(?<!\\);", value)]


def split_name(full: str) -> Tuple[str, str]:
    """Return (given, family). The last word is treated as the family name."""
    parts = full.split(" ")
    if len(parts) == 1:
        return parts[0], ""
    return " ".join(parts[:-1]), parts[-1]


def fold_line(line: str) -> str:
    """Fold to 75 octets per line without splitting UTF-8 characters."""
    if len(line.encode("utf-8")) <= 75:
        return line
    out: List[str] = []
    current: List[str] = []
    size, limit = 0, 75
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > limit:
            out.append("".join(current))
            current, size, limit = [], 0, 74   # continuation lines start with a space
        current.append(ch)
        size += width
    out.append("".join(current))
    return "\r\n ".join(out)


def build_vcard(c: Dict[str, str], uid: str, photo_b64: Optional[str],
                extra_urls: Iterable[Tuple[str, str]] = ()) -> str:
    """Build a vCard 3.0. `extra_urls` are (label, url) pairs written after the
    social profiles, e.g. the public profile link or custom links."""
    get = lambda key: c.get(key) or ""  # noqa: E731
    given, family = split_name(c["name"])
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        "PRODID:" + PRODID,
        "N:%s;%s;;%s;%s" % (escape_text(family), escape_text(given),
                            escape_text(get("prefix")), escape_text(get("suffix"))),
        "FN:" + escape_text(c["name"]),
    ]
    if get("nickname"):
        lines.append("NICKNAME:" + escape_text(get("nickname")))
    if get("org") or get("department"):
        org = escape_text(get("org"))
        if get("department"):
            org += ";" + escape_text(get("department"))
        lines.append("ORG:" + org)
    if get("title"):
        lines.append("TITLE:" + escape_text(get("title")))
    if get("phone"):
        lines.append("TEL;TYPE=CELL:" + get("phone"))
    if get("phone_work"):
        lines.append("TEL;TYPE=WORK,VOICE:" + get("phone_work"))
    if get("phone_home"):
        lines.append("TEL;TYPE=HOME,VOICE:" + get("phone_home"))
    if get("fax"):
        lines.append("TEL;TYPE=WORK,FAX:" + get("fax"))
    if get("email"):
        lines.append("EMAIL;TYPE=INTERNET:" + get("email"))
    if get("email2"):
        lines.append("EMAIL;TYPE=INTERNET,HOME:" + get("email2"))
    adr = [get(k) for k in ("street", "city", "region", "postal_code", "country")]
    if any(adr):
        lines.append("ADR;TYPE=WORK:;;" + ";".join(escape_text(p) for p in adr))
    if get("website"):
        lines.append("URL:" + get("website"))
    item = 0
    for key, (label, _, _) in SOCIAL_FIELDS.items():
        if get(key):
            item += 1
            lines.append("item%d.URL:%s" % (item, get(key)))
            lines.append("item%d.X-ABLabel:%s" % (item, escape_text(label)))
    for label, url in extra_urls:
        item += 1
        lines.append("item%d.URL:%s" % (item, url))
        lines.append("item%d.X-ABLabel:%s" % (item, escape_text(label)))
    if get("birthday"):
        lines.append("BDAY:" + get("birthday"))
    if get("note"):
        lines.append("NOTE:" + escape_text(get("note")))
    if photo_b64:
        lines.append("PHOTO;ENCODING=b;TYPE=JPEG:" + photo_b64)
    lines.append("UID:urn:uuid:" + uid)
    lines.append("END:VCARD")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"


CONTACT_QR_BYTES = 350      # more than this makes a QR code too dense for a small printed card


def contact_qr_text(c: Dict[str, str], profile_url: str) -> str:
    """A short vCard to put inside a QR code: the phone's camera opens the new
    contact form directly, without a website or a download.

    Essentials only. If it is still long, the job title and then the company are
    left out; the profile link leads to everything else."""
    get = lambda key: c.get(key) or ""  # noqa: E731
    given, family = split_name(c["name"])

    def build(*keys: str) -> str:
        optional = {"org": "ORG:", "title": "TITLE:"}
        lines = ["BEGIN:VCARD", "VERSION:3.0", "N:%s;%s;;;" % (escape_text(family), escape_text(given)),
                 "FN:" + escape_text(c["name"])]
        lines += [optional[k] + escape_text(get(k)) for k in keys if get(k)]
        lines += [prefix + get(k) for k, prefix in (("phone", "TEL;TYPE=CELL:"), ("phone_work", "TEL;TYPE=WORK:"),
                                                    ("email", "EMAIL:")) if get(k)]
        return "\r\n".join(lines + ["URL:" + profile_url, "END:VCARD"])

    for keys in (("org", "title"), ("org",)):
        text = build(*keys)
        if len(text.encode("utf-8")) <= CONTACT_QR_BYTES:
            return text
    return build()


def _parse(text: str) -> List[Tuple[str, str, str, str]]:
    """Return (group, NAME, params, value) for every property."""
    unfolded = re.sub(r"\r?\n[ \t]", "", text)
    props = []
    for line in re.split(r"\r?\n", unfolded):
        if ":" not in line:
            continue
        head, value = line.split(":", 1)
        name, _, params = head.partition(";")
        group = ""
        if "." in name:
            group, name = name.split(".", 1)
        props.append((group.lower(), name.upper(), params.upper(), value))
    return props


def _phone_label(params: str) -> str:
    if "FAX" in params:
        return "Fax"
    if "WORK" in params:
        return "Work"
    if "HOME" in params:
        return "Home"
    return "Mobile"


def read_vcard(text: str) -> Dict:
    """Read a vCard into display-ready data (used by the contact page)."""
    props = _parse(text)
    labels = {g: unescape_text(v) for g, n, _, v in props if n == "X-ABLABEL" and g}
    first = {}
    for g, n, p, v in props:
        first.setdefault(n, v)

    n_parts = split_structured(first.get("N", "")) + [""] * 5
    org_parts = [p for p in split_structured(first.get("ORG", ""))]
    adr_parts = (split_structured(first.get("ADR", "")) + [""] * 7)[2:7]

    phones = [(_phone_label(p), v) for g, n, p, v in props if n == "TEL" and v]
    emails = [("Email" if "HOME" not in p else "Email (personal)", v) for g, n, p, v in props if n == "EMAIL" and v]
    urls = [(labels.get(g, "Website") if g else "Website", v) for g, n, p, v in props
            if n == "URL" and re.match(r"^https?://", v, re.I)]

    birthday = first.get("BDAY", "")
    birthday_text = birthday
    try:
        d = dt.date.fromisoformat(birthday[:10])
        birthday_text = "%d %s" % (d.day, d.strftime("%B %Y"))
    except ValueError:
        pass

    return {
        "name": unescape_text(first.get("FN", "")),
        "prefix": n_parts[3],
        "suffix": n_parts[4],
        "nickname": unescape_text(first.get("NICKNAME", "")),
        "org": org_parts[0] if org_parts else "",
        "department": org_parts[1] if len(org_parts) > 1 else "",
        "title": unescape_text(first.get("TITLE", "")),
        "phone": first.get("TEL", ""),
        "email": first.get("EMAIL", ""),
        "phones": phones,
        "emails": emails,
        "urls": urls,
        "address": [p for p in adr_parts if p],
        "birthday": birthday_text,
        "note": unescape_text(first.get("NOTE", "")),
        "photo": re.sub(r"\s+", "", first.get("PHOTO", "")),
    }
