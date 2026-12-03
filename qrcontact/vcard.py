"""vCard 3.0 (RFC 2425 / RFC 2426) builder and minimal reader."""

import re
from typing import Dict, List, Optional, Tuple

PRODID = "-//QR Contact//EN"


def escape_text(value: str) -> str:
    return (value.replace("\\", "\\\\")
                 .replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")
                 .replace(";", "\\;").replace(",", "\\,"))


def unescape_text(value: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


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


def build_vcard(contact: Dict[str, str], uid: str, photo_b64: Optional[str]) -> str:
    given, family = split_name(contact["name"])
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        "PRODID:" + PRODID,
        "N:%s;%s;;;" % (escape_text(family), escape_text(given)),
        "FN:" + escape_text(contact["name"]),
    ]
    if contact.get("org"):
        lines.append("ORG:" + escape_text(contact["org"]))
    if contact.get("title"):
        lines.append("TITLE:" + escape_text(contact["title"]))
    lines.append("TEL;TYPE=CELL:" + contact["phone"])
    if contact.get("email"):
        lines.append("EMAIL;TYPE=INTERNET:" + contact["email"])
    if photo_b64:
        lines.append("PHOTO;ENCODING=b;TYPE=JPEG:" + photo_b64)
    lines.append("UID:urn:uuid:" + uid)
    lines.append("END:VCARD")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"


def read_vcard(text: str) -> Dict[str, str]:
    """Read the fields QR Contact writes (used to render the contact page)."""
    unfolded = re.sub(r"\r?\n[ \t]", "", text)
    props: Dict[str, str] = {}
    for line in re.split(r"\r?\n", unfolded):
        if ":" not in line:
            continue
        head, value = line.split(":", 1)
        name = head.split(";", 1)[0].upper()
        props.setdefault(name, value)
    org = props.get("ORG", "")
    org = re.sub(r"(?<!\\);+$", "", org)  # drop empty trailing ORG units
    return {
        "name": unescape_text(props.get("FN", "")),
        "phone": props.get("TEL", ""),
        "email": props.get("EMAIL", ""),
        "org": unescape_text(org),
        "title": unescape_text(props.get("TITLE", "")),
        "photo": re.sub(r"\s+", "", props.get("PHOTO", "")),
    }
