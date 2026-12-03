#!/usr/bin/env python3
"""vCard Studio - trusted publisher.

This script is the only component that writes contact files. It runs inside
GitHub Actions (on the repository's default branch, so its code is trusted)
and is triggered by issues created from the "Publish contact" issue form.

It never trusts the browser:
  * the submission is parsed from the issue body as data (never executed or
    interpolated into a shell command),
  * every field is validated again with the same rules as the website,
  * the photo is decoded and re-encoded with Pillow (strips metadata, proves
    it is a real image),
  * the vCard is rebuilt here from the validated fields,
  * the contact ID is generated here with a CSPRNG and the file is created
    with exclusive-create so nothing can ever be overwritten,
  * all paths are fixed to the contacts/ and receipts/ directories.

Sub-commands (see .github/workflows/publish-contact.yml):
  publish          validate an issue submission and write the files
  finalize         comment on / label / close the issue after the push
  delete           remove a published contact (``/delete`` comment)
  finalize-delete  comment on / redact / close the issue after the push
  fail             report an unexpected workflow failure on the issue

For local testing, ``--offline`` skips every GitHub API call and
``--event-file`` / ``--site-url`` replace the Actions environment.
"""

import argparse
import base64
import binascii
import datetime as dt
import io
import json
import os
import re
import secrets
import sys
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
CONTACTS_DIR = ROOT / "contacts"
RECEIPTS_DIR = ROOT / "receipts"

BEGIN_MARKER = "-----BEGIN VCARD STUDIO SUBMISSION-----"
END_MARKER = "-----END VCARD STUDIO SUBMISSION-----"
CONSENT_RE = re.compile(r"^\s*-\s*\[[xX]\]\s*I confirm\b", re.MULTILINE)
PUBLISHED_MARKER_RE = re.compile(
    r"<!-- vcard-studio:published id=([a-f0-9]{10}) nonce=([a-f0-9]{32}) -->"
)

PAYLOAD_VERSION = 1
MAX_BODY_CHARS = 65536
MAX_PAYLOAD_CHARS = 60000
MAX_PHOTO_B64_CHARS = 56000          # ~42 KB of JPEG
MAX_PHOTO_DIMENSION = 1024
MIN_PHOTO_DIMENSION = 32
ID_BYTES = 5                         # 10 hex characters
ID_RE = re.compile(r"^[a-f0-9]{10}$")
NONCE_RE = re.compile(r"^[a-f0-9]{32}$")

LIMITS = {"name": 100, "org": 100, "title": 100, "phone": 30, "email": 254}

# Same character classes as assets/js/validation.js - keep them in sync.
WHITESPACE_RE = re.compile(
    "[ \t\r\n\u00a0\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+"
)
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

TRUSTED_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}

LABEL_PUBLISHED = "contact-published"
LABEL_REJECTED = "contact-rejected"
LABEL_FAILED = "publish-failed"
LABEL_AWAITING = "awaiting-approval"
LABEL_APPROVED = "approved"
LABEL_REMOVED = "contact-removed"


class Rejection(Exception):
    """A user-facing validation error. The message is safe to post publicly."""


# ---------------------------------------------------------------------------
# Text normalisation and validation (mirrors assets/js/validation.js)
# ---------------------------------------------------------------------------

def normalize_text(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Rejection("The submission contains a field with an invalid type.")
    value = unicodedata.normalize("NFC", value)
    value = WHITESPACE_RE.sub(" ", value).strip()
    return value


def check_text(label: str, value: str, limit: int, required: bool) -> str:
    if not value:
        if required:
            raise Rejection("%s is required." % label)
        return ""
    if FORBIDDEN_RE.search(value):
        raise Rejection("%s contains characters that are not allowed." % label)
    if len(value) > limit:
        raise Rejection("%s must be at most %d characters." % (label, limit))
    return value


def validate_phone(value: str) -> str:
    value = check_text("Contact number", value, LIMITS["phone"], True)
    if not PHONE_RE.match(value) or "+" in value[1:]:
        raise Rejection(
            "Contact number may only contain digits, spaces, a leading +, "
            "and the characters ( ) - ."
        )
    digits = sum(ch.isdigit() for ch in value)
    if digits < 7 or digits > 15:
        raise Rejection("Contact number must contain between 7 and 15 digits.")
    return value


def validate_email(value: str) -> str:
    value = check_text("Email address", value, LIMITS["email"], False)
    if value and not EMAIL_RE.match(value):
        raise Rejection("Email address is not valid.")
    return value


def validate_payload(payload: Dict) -> Dict:
    if not isinstance(payload, dict):
        raise Rejection("The submission code is not valid.")
    if payload.get("v") != PAYLOAD_VERSION:
        raise Rejection("The submission code was made by an unsupported version of vCard Studio.")
    allowed = {"v", "nonce", "name", "phone", "email", "org", "title", "photo", "consent"}
    if set(payload) - allowed:
        raise Rejection("The submission code contains unexpected fields.")
    nonce = payload.get("nonce")
    if not isinstance(nonce, str) or not NONCE_RE.match(nonce):
        raise Rejection("The submission code is missing its reference number.")
    if payload.get("consent") is not True:
        raise Rejection("Consent to publish was not given.")
    photo = payload.get("photo") or ""
    if not isinstance(photo, str):
        raise Rejection("The profile photo is not valid.")
    return {
        "nonce": nonce,
        "name": check_text("Full name", normalize_text(payload.get("name")), LIMITS["name"], True),
        "phone": validate_phone(normalize_text(payload.get("phone"))),
        "email": validate_email(normalize_text(payload.get("email"))),
        "org": check_text("Organization", normalize_text(payload.get("org")), LIMITS["org"], False),
        "title": check_text("Position", normalize_text(payload.get("title")), LIMITS["title"], False),
        "photo": re.sub(r"\s+", "", photo),
    }


def extract_payload(body: Optional[str]) -> Dict:
    if not body:
        raise Rejection("The issue does not contain a submission code.")
    if len(body) > MAX_BODY_CHARS:
        raise Rejection("The submission is too large.")
    start = body.find(BEGIN_MARKER)
    end = body.find(END_MARKER)
    if start < 0 or end < 0 or end < start:
        raise Rejection(
            "The submission code is missing or incomplete. Paste the whole code, "
            "including the BEGIN and END lines."
        )
    if body.find(BEGIN_MARKER, start + 1) >= 0:
        raise Rejection("The issue contains more than one submission code.")
    inner = body[start + len(BEGIN_MARKER):end].strip()
    if not inner or len(inner) > MAX_PAYLOAD_CHARS:
        raise Rejection("The submission code is empty or too large.")
    try:
        return json.loads(inner)
    except ValueError:
        raise Rejection(
            "The submission code could not be read. It may have been changed "
            "while copying; please create it again on the website."
        )


def check_consent(body: str) -> None:
    if not CONSENT_RE.search(body or ""):
        raise Rejection("The consent checkbox on the issue form was not ticked.")


# ---------------------------------------------------------------------------
# Photo
# ---------------------------------------------------------------------------

def process_photo(b64: str) -> Optional[bytes]:
    """Decode, verify and re-encode the photo. Returns clean JPEG bytes."""
    if not b64:
        return None
    if len(b64) > MAX_PHOTO_B64_CHARS:
        raise Rejection("The profile photo is too large.")
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise Rejection("The profile photo data is corrupted.")
    if raw[:3] != b"\xff\xd8\xff":
        raise Rejection("The profile photo must be a JPEG image.")
    try:
        from PIL import Image  # imported lazily so text-only tests need no Pillow
    except ImportError:  # pragma: no cover - environment problem, not user error
        raise RuntimeError("Pillow is required to process photos")
    Image.MAX_IMAGE_PIXELS = MAX_PHOTO_DIMENSION * MAX_PHOTO_DIMENSION
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format != "JPEG":
                raise Rejection("The profile photo must be a JPEG image.")
            width, height = img.size
            if not (MIN_PHOTO_DIMENSION <= width <= MAX_PHOTO_DIMENSION
                    and MIN_PHOTO_DIMENSION <= height <= MAX_PHOTO_DIMENSION):
                raise Rejection("The profile photo has unsupported dimensions.")
            img.load()
            clean = img.convert("RGB")
        out = io.BytesIO()
        clean.save(out, "JPEG", quality=85, optimize=True)
        return out.getvalue()
    except Rejection:
        raise
    except Exception:
        raise Rejection("The profile photo could not be decoded.")


# ---------------------------------------------------------------------------
# vCard 3.0 (mirrors assets/js/vcard.js)
# ---------------------------------------------------------------------------

def escape_text(value: str) -> str:
    return (value.replace("\\", "\\\\")
                 .replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")
                 .replace(";", "\\;").replace(",", "\\,"))


def split_name(full: str) -> Tuple[str, str]:
    """Return (given, family). The last word is treated as the family name."""
    parts = full.split(" ")
    if len(parts) == 1:
        return parts[0], ""
    return " ".join(parts[:-1]), parts[-1]


def fold_line(line: str) -> str:
    """Fold to 75 octets per line (RFC 2425/6350) without splitting characters."""
    if len(line.encode("utf-8")) <= 75:
        return line
    out: List[str] = []
    current: List[str] = []
    size = 0
    limit = 75
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > limit:
            out.append("".join(current))
            current, size, limit = [], 0, 74   # continuation lines start with a space
        current.append(ch)
        size += width
    out.append("".join(current))
    return "\r\n ".join(out)


def build_vcard(contact: Dict, uid: str, photo_b64: Optional[str]) -> str:
    given, family = split_name(contact["name"])
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        "PRODID:-//vCard Studio//EN",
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


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def safe_path(directory: Path, name: str) -> Path:
    path = (directory / name).resolve()
    if path.parent != directory.resolve():
        raise RuntimeError("Refusing to write outside %s" % directory)
    return path


def new_contact_id() -> str:
    for _ in range(20):
        cid = secrets.token_hex(ID_BYTES)
        if not safe_path(CONTACTS_DIR, cid + ".vcf").exists():
            return cid
    raise RuntimeError("Could not allocate a unique contact ID")


def write_exclusive(path: Path, data: bytes) -> None:
    # 'xb' fails if the file already exists: contacts are never overwritten.
    with open(path, "xb") as handle:
        handle.write(data)


def read_receipt(nonce: str) -> Optional[Dict]:
    path = safe_path(RECEIPTS_DIR, nonce + ".json")
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# GitHub API (urllib only, so the workflow needs no extra dependencies)
# ---------------------------------------------------------------------------

class GitHub:
    def __init__(self, repo: str, token: Optional[str], offline: bool):
        self.repo = repo
        self.token = token
        self.offline = offline

    def call(self, method: str, path: str, body=None):
        if self.offline:
            print("[offline] %s %s" % (method, path))
            return None
        url = "https://api.github.com" + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "vcard-studio-publisher")
        if self.token:
            req.add_header("Authorization", "Bearer " + self.token)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    def issue(self, number: int) -> str:
        return "/repos/%s/issues/%d" % (self.repo, number)

    def comment(self, number: int, text: str) -> None:
        self.call("POST", self.issue(number) + "/comments", {"body": text})

    def add_labels(self, number: int, labels: List[str]) -> None:
        self.call("POST", self.issue(number) + "/labels", {"labels": labels})

    def remove_label(self, number: int, label: str) -> None:
        try:
            self.call("DELETE", self.issue(number) + "/labels/" + label)
        except urllib.error.HTTPError:
            pass

    def close(self, number: int, reason: str) -> None:
        self.call("PATCH", self.issue(number), {"state": "closed", "state_reason": reason})


def issue_labels(issue: Dict) -> List[str]:
    return [lbl.get("name", "") for lbl in issue.get("labels") or []]


def resolve_site_url(gh: GitHub, override: Optional[str]) -> str:
    candidate = (override or os.environ.get("VCARD_SITE_URL") or "").strip()
    if not candidate and not gh.offline:
        try:
            pages = gh.call("GET", "/repos/%s/pages" % gh.repo) or {}
            candidate = pages.get("html_url") or ""
        except urllib.error.HTTPError as exc:
            print("Pages API unavailable (%s); using the default github.io URL" % exc.code)
    if not candidate:
        owner, name = gh.repo.split("/", 1)
        host = "%s.github.io" % owner.lower()
        candidate = "https://%s/" % host if name.lower() == host else "https://%s/%s/" % (host, name)
    if not re.match(r"^https?://[A-Za-z0-9.\-:]+(/[A-Za-z0-9._~\-/]*)?$", candidate):
        raise RuntimeError("Site URL is not a plain http(s) URL")
    return candidate if candidate.endswith("/") else candidate + "/"


def enforce_limits(gh: GitHub, issue: Dict) -> None:
    """Per-user rate limit and optional minimum account age."""
    if gh.offline or issue.get("author_association") in TRUSTED_ASSOCIATIONS:
        return
    login = issue["user"]["login"]
    now = dt.datetime.now(dt.timezone.utc)

    min_age = int(os.environ.get("VCARD_MIN_ACCOUNT_AGE_DAYS") or 0)
    if min_age > 0:
        user = gh.call("GET", "/users/%s" % login) or {}
        created = parse_time(user.get("created_at"))
        if created and (now - created).days < min_age:
            raise Rejection(
                "This repository only accepts submissions from GitHub accounts "
                "older than %d days." % min_age
            )

    limit = int(os.environ.get("VCARD_DAILY_LIMIT") or 5)
    since = (now - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    issues = gh.call(
        "GET",
        "/repos/%s/issues?creator=%s&labels=%s&state=all&since=%s&per_page=100"
        % (gh.repo, login, LABEL_PUBLISHED, since),
    ) or []
    recent = [i for i in issues
              if (parse_time(i.get("created_at")) or now) > now - dt.timedelta(days=1)]
    if len(recent) >= limit:
        raise Rejection(
            "You have reached the limit of %d published contacts per 24 hours. "
            "Please try again later." % limit
        )


def parse_time(value: Optional[str]) -> Optional[dt.datetime]:
    if not value:
        return None
    return dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def set_outputs(**values: str) -> None:
    for key, value in values.items():
        value = re.sub(r"[\r\n]", "", str(value))
        print("output %s=%s" % (key, value))
        target = os.environ.get("GITHUB_OUTPUT")
        if target:
            with open(target, "a", encoding="utf-8") as handle:
                handle.write("%s=%s\n" % (key, value))


def reject(gh: GitHub, number: int, message: str) -> None:
    print("Rejected: %s" % message)
    gh.comment(number, (
        "### ❌ This contact could not be published\n\n"
        "%s\n\n"
        "Nothing was published. Return to vCard Studio, fix the problem and "
        "create a new submission." % message
    ))
    gh.add_labels(number, [LABEL_REJECTED])
    gh.remove_label(number, LABEL_AWAITING)
    gh.close(number, "not_planned")
    set_outputs(status="rejected")


def cmd_publish(args, event: Dict, gh: GitHub) -> None:
    issue = event["issue"]
    number = int(issue["number"])
    action = event.get("action", "opened")
    labels = issue_labels(issue)

    if LABEL_PUBLISHED in labels or LABEL_REJECTED in labels or LABEL_REMOVED in labels:
        print("Issue already processed; nothing to do.")
        set_outputs(status="skipped")
        return

    approval_required = os.environ.get("VCARD_REQUIRE_APPROVAL", "").lower() == "true"
    approved = action == "labeled" and (event.get("label") or {}).get("name") == LABEL_APPROVED
    if action == "labeled" and not (approved and approval_required):
        set_outputs(status="skipped")
        return

    try:
        if os.environ.get("VCARD_PUBLISHING_ENABLED", "true").lower() == "false":
            raise Rejection("Publishing is paused by the site owner. Please try again later.")

        body = issue.get("body") or ""
        check_consent(body)
        contact = validate_payload(extract_payload(body))

        if (approval_required and not approved
                and issue.get("author_association") not in TRUSTED_ASSOCIATIONS):
            gh.add_labels(number, [LABEL_AWAITING])
            gh.comment(number, (
                "### ⏳ Waiting for approval\n\n"
                "Your submission is valid. A maintainer will review it and add the "
                "`approved` label to publish it. You can keep the vCard Studio tab "
                "open or come back to it later."
            ))
            set_outputs(status="awaiting")
            return

        if not approved:
            enforce_limits(gh, issue)

        site_url = resolve_site_url(gh, args.site_url)

        existing = read_receipt(contact["nonce"])
        if existing:
            if existing.get("issue") == number and ID_RE.match(existing.get("id", "")):
                print("Receipt already exists for this issue; re-finalizing.")
                set_outputs(status="published", id=existing["id"], url=existing["url"],
                            nonce=contact["nonce"])
                return
            raise Rejection(
                "This submission code has already been used. Create a new "
                "submission on the website."
            )

        photo = process_photo(contact["photo"])
        photo_b64 = base64.b64encode(photo).decode("ascii") if photo else None
        cid = new_contact_id()
        url = site_url + "contacts/" + cid + ".vcf"
        vcard = build_vcard(contact, str(uuid.uuid4()), photo_b64)

        receipt = {
            "id": cid,
            "url": url,
            "issue": number,
            "published_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        CONTACTS_DIR.mkdir(exist_ok=True)
        RECEIPTS_DIR.mkdir(exist_ok=True)
        write_exclusive(safe_path(CONTACTS_DIR, cid + ".vcf"), vcard.encode("utf-8"))
        write_exclusive(safe_path(RECEIPTS_DIR, contact["nonce"] + ".json"),
                        (json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
        print("Wrote contacts/%s.vcf (%d bytes)" % (cid, len(vcard)))
        set_outputs(status="published", id=cid, url=url, nonce=contact["nonce"])
    except Rejection as exc:
        reject(gh, number, str(exc))


def cmd_finalize(args, event: Dict, gh: GitHub) -> None:
    number = int(event["issue"]["number"])
    if not ID_RE.match(args.contact_id) or not NONCE_RE.match(args.nonce):
        raise RuntimeError("Invalid finalize arguments")
    gh.comment(number, (
        "### ✅ Your contact has been published\n\n"
        "Public vCard URL: %s\n\n"
        "It becomes reachable as soon as the GitHub Pages deployment finishes "
        "(usually within 1–3 minutes). Go back to the vCard Studio tab to get "
        "your QR code; it will appear automatically.\n\n"
        "To remove this contact from the website later, comment `/delete` on "
        "this issue.\n\n"
        "<!-- vcard-studio:published id=%s nonce=%s -->"
        % (args.url, args.contact_id, args.nonce)
    ))
    gh.add_labels(number, [LABEL_PUBLISHED])
    gh.remove_label(number, LABEL_AWAITING)
    gh.close(number, "completed")


def find_published(gh: GitHub, number: int) -> Optional[Tuple[str, str]]:
    page = 1
    while page <= 10:
        comments = gh.call("GET", gh.issue(number) + "/comments?per_page=100&page=%d" % page) or []
        for c in comments:
            if (c.get("user") or {}).get("login") != "github-actions[bot]":
                continue
            match = PUBLISHED_MARKER_RE.search(c.get("body") or "")
            if match:
                return match.group(1), match.group(2)
        if len(comments) < 100:
            break
        page += 1
    return None


def cmd_delete(args, event: Dict, gh: GitHub) -> None:
    issue = event["issue"]
    comment = event.get("comment") or {}
    number = int(issue["number"])
    if (comment.get("body") or "").strip().lower() != "/delete":
        set_outputs(status="skipped")
        return
    if LABEL_PUBLISHED not in issue_labels(issue):
        gh.comment(number, "There is no published contact on this issue to delete.")
        set_outputs(status="skipped")
        return
    commenter = (comment.get("user") or {}).get("login")
    if (commenter != issue["user"]["login"]
            and comment.get("author_association") not in TRUSTED_ASSOCIATIONS):
        gh.comment(number, "Only the person who submitted this contact, or a maintainer, can delete it.")
        set_outputs(status="skipped")
        return

    if args.contact_id and args.nonce:
        found = (args.contact_id, args.nonce)          # offline testing
    else:
        found = find_published(gh, number)
    if not found or not ID_RE.match(found[0]) or not NONCE_RE.match(found[1]):
        gh.comment(number, "The published contact for this issue could not be found. A maintainer will help.")
        set_outputs(status="skipped")
        return
    cid, nonce = found
    removed = False
    for path in (safe_path(CONTACTS_DIR, cid + ".vcf"), safe_path(RECEIPTS_DIR, nonce + ".json")):
        if path.exists():
            path.unlink()
            removed = True
    print("Removed contact %s" % cid if removed else "Files already absent")
    set_outputs(status="deleted", id=cid)


def cmd_finalize_delete(args, event: Dict, gh: GitHub) -> None:
    number = int(event["issue"]["number"])
    gh.call("PATCH", gh.issue(number), {
        "body": "_The submission data was removed at the submitter's request._",
    })
    gh.comment(number, (
        "### 🗑️ Contact removed\n\n"
        "The vCard file has been deleted from the website, and the submission "
        "has been removed from this issue. The QR code no longer works.\n\n"
        "Note: earlier versions remain in the repository's Git history and in "
        "this issue's edit history until a maintainer purges them."
    ))
    gh.remove_label(number, LABEL_PUBLISHED)
    gh.add_labels(number, [LABEL_REMOVED])
    gh.close(number, "completed")


def cmd_fail(args, event: Dict, gh: GitHub) -> None:
    number = int(event["issue"]["number"])
    gh.comment(number, (
        "### ⚠️ Publishing failed\n\n"
        "An unexpected error occurred in the publishing workflow. Nothing has "
        "been published. The maintainer has been notified via the failed "
        "workflow run and can re-run it."
    ))
    gh.add_labels(number, [LABEL_FAILED])


COMMANDS = {
    "publish": cmd_publish,
    "finalize": cmd_finalize,
    "delete": cmd_delete,
    "finalize-delete": cmd_finalize_delete,
    "fail": cmd_fail,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=sorted(COMMANDS))
    parser.add_argument("--event-file", default=os.environ.get("GITHUB_EVENT_PATH"))
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "owner/repo"))
    parser.add_argument("--offline", action="store_true", help="skip all GitHub API calls")
    parser.add_argument("--site-url", default=None)
    parser.add_argument("--contact-id", default="")
    parser.add_argument("--nonce", default="")
    parser.add_argument("--url", default="")
    args = parser.parse_args(argv)

    if not args.event_file:
        parser.error("--event-file is required outside GitHub Actions")
    with open(args.event_file, encoding="utf-8") as handle:
        event = json.load(handle)
    if "issue" not in event or event["issue"].get("pull_request"):
        print("Not an issue event; nothing to do.")
        return 0

    gh = GitHub(args.repo, os.environ.get("GITHUB_TOKEN"), args.offline)
    COMMANDS[args.command](args, event, gh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
