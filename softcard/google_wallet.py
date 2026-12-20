"""Google Wallet: a profile as a card in the Google Wallet app (a "generic pass").

  GET /dashboard/p/<slug>/google-wallet   creates or updates the profile's pass at
      Google, remembers it (wallet_passes), and sends the owner to Google's
      "Add to Google Wallet" page.

Basic profiles show Softcard's logo and name on the card. Premium profiles show
the company (or the person) instead, with their photo or company logo.

A background thread keeps the cards up to date: every SYNC_EVERY seconds it
rebuilds each remembered pass, sends it to Google if it changed (an edit, a new
photo, the end of Premium), and retires the passes of deleted profiles.

Settings (docs/google_wallet.md). Without the first two, nothing is shown:
  GOOGLE_WALLET_ISSUER_ID   the issuer ID from the Google Pay & Wallet Console
  GOOGLE_WALLET_KEY         the service account's JSON key, as JSON or base64
  GOOGLE_WALLET_ONLY        comma-separated emails that see the button (while
                            Google hasn't approved the account); empty: everyone

Google's REST API and its token endpoint are called with the standard library;
the `cryptography` package signs the tokens (RS256).
"""

import base64
import hashlib
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

from flask import Blueprint, Flask, abort, current_app, redirect

from . import repo
from .auth import current_user, db, limited, login_required
from .profile_schema import THEMES, display_url, present, visible_profile

log = logging.getLogger(__name__)
bp = Blueprint("google_wallet", __name__)

API = "https://walletobjects.googleapis.com/walletobjects/v1"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/wallet_object.issuer"
SAVE_URL = "https://pay.google.com/gp/v/save/"
CLASS_SUFFIX = "softcard_profile"
SYNC_EVERY = 300          # seconds between checks for changed cards
SYNC_BATCH = 200          # passes looked at per check
FIRST_SYNC = 60


class WalletError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------- settings

def _read_key(raw: str) -> Optional[Dict[str, Any]]:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        text = raw if raw.startswith("{") else base64.b64decode(raw + "=" * (-len(raw) % 4)).decode()
        key = json.loads(text)
        if key.get("client_email") and key.get("private_key"):
            return key
    except (ValueError, UnicodeDecodeError):
        pass
    log.error("GOOGLE_WALLET_KEY is not a service account key (JSON, or JSON in base64): Google Wallet is off")
    return None


def settings(app: Optional[Flask] = None) -> Optional[Dict[str, Any]]:
    """Issuer ID and key, or None when Google Wallet isn't set up."""
    app = app or current_app
    cached = app.extensions.get("softcard.wallet")
    if cached is None:
        issuer = str(app.config.get("GOOGLE_WALLET_ISSUER_ID") or "").strip()
        key = _read_key(app.config.get("GOOGLE_WALLET_KEY") or "")
        cached = {"issuer": issuer, "key": key, "token": None, "class_ready": False} if issuer and key else {}
        app.extensions["softcard.wallet"] = cached
    return cached or None


def offered_to(email: str) -> bool:
    """May this account see the button? GOOGLE_WALLET_ONLY limits it to testers."""
    if not settings():
        return False
    only = [e.strip().lower() for e in str(current_app.config.get("GOOGLE_WALLET_ONLY") or "").split(",") if e.strip()]
    return not only or (email or "").lower() in only


# ---------------------------------------------------------------- signing

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def sign(claims: Dict[str, Any], key: Dict[str, Any]) -> str:
    """A JSON Web Token signed with the service account's private key (RS256)."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    header = {"alg": "RS256", "typ": "JWT"}
    if key.get("private_key_id"):
        header["kid"] = key["private_key_id"]
    body = _b64(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        _b64(json.dumps(claims, separators=(",", ":")).encode())
    private = serialization.load_pem_private_key(key["private_key"].encode(), password=None)
    return body + "." + _b64(private.sign(body.encode(), padding.PKCS1v15(), hashes.SHA256()))


# ---------------------------------------------------------------- Google's API

def _http(req: urllib.request.Request, what: str) -> Dict[str, Any]:
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raise WalletError("%s answered %s: %s" % (what, exc.code, exc.read()[:300]), exc.code) from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise WalletError("%s failed: %s" % (what, exc)) from exc


def _token(s: Dict[str, Any]) -> str:
    """An access token for the API, kept until shortly before it expires."""
    token = s.get("token")
    if token and token[1] > time.time() + 60:
        return token[0]
    now = int(time.time())
    assertion = sign({"iss": s["key"]["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600},
                     s["key"])
    data = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                   "assertion": assertion}).encode()
    answer = _request_token(data)
    s["token"] = (answer["access_token"], now + int(answer.get("expires_in", 3600)))
    return s["token"][0]


def _request_token(data: bytes) -> Dict[str, Any]:
    req = urllib.request.Request(TOKEN_URL, data=data, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    answer = _http(req, "Google's token endpoint")
    if not answer.get("access_token"):
        raise WalletError("Google's token endpoint gave no access token")
    return answer


def _request(method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    s = settings()
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + _token(s), "Content-Type": "application/json"})
    return _http(req, "%s %s" % (method, path))


def class_id() -> str:
    return "%s.%s" % (settings()["issuer"], CLASS_SUFFIX)


def _ensure_class() -> None:
    """The one pass class all cards belong to, created at Google the first time."""
    s = settings()
    if s["class_ready"]:
        return
    try:
        _request("GET", "/genericClass/" + class_id())
    except WalletError as exc:
        if exc.status != 404:
            raise
        _request("POST", "/genericClass", {"id": class_id()})
    s["class_ready"] = True


def _put_object(obj: Dict[str, Any]) -> None:
    """Create the pass at Google, or replace it if it exists."""
    try:
        _request("POST", "/genericObject", obj)
    except WalletError as exc:
        if exc.status != 409:                                  # 409: it exists already
            raise
        _request("PUT", "/genericObject/" + obj["id"], obj)


def save_url(object_id: str, origin: str) -> str:
    """Google's page that adds the pass to the visitor's Google Wallet."""
    s = settings()
    claims = {"iss": s["key"]["client_email"], "aud": "google", "typ": "savetowallet", "iat": int(time.time()),
              "origins": [origin], "payload": {"genericObjects": [{"id": object_id, "classId": class_id()}]}}
    return SAVE_URL + sign(claims, s["key"])


# ---------------------------------------------------------------- the card

def _text(value: str) -> Dict[str, Any]:
    return {"defaultValue": {"language": "en", "value": value}}


def object_id(row: Dict[str, Any]) -> str:
    return "%s.p_%s" % (settings()["issuer"], row["slug"])


def pass_object(row: Dict[str, Any], oid: str, base: str) -> Dict[str, Any]:
    """The pass for one profile. Basic: Softcard's logo and name. Premium: no Softcard."""
    from .profiles import urls                                 # here: profiles.py imports this module
    d = visible_profile(row["data"], row["premium"])
    p = present(d)
    links = urls(row)
    name = p["display_name"] or p["name"] or row["label"] or "Contact"
    company = " · ".join(x for x in (d["org"], d["department"]) if x)
    if row["premium"]:
        title = d["org"] or d["title"] or name
        picture = links["photo"] or links["logo"]
        logo = {"sourceUri": {"uri": base + picture}, "contentDescription": _text(name if links["photo"] else d["org"] or name)} \
            if picture else None
    else:
        title = "Softcard"
        logo = {"sourceUri": {"uri": base + "/assets/images/icon-512.png"}, "contentDescription": _text("Softcard")}

    rows = [("company", "Company", company), ("phone", "Phone", d["phone"] or d["phone_work"]),
            ("email", "Email", d["email"] or d["email2"]), ("website", "Website", display_url(d["website"]))]
    obj: Dict[str, Any] = {
        "id": oid, "classId": class_id(), "state": "ACTIVE",
        "hexBackgroundColor": THEMES.get(d["accent"], THEMES["teal"])["main"],
        "cardTitle": _text(title),
        "header": _text(name),
        "barcode": {"type": "QR_CODE", "value": links["url"], "alternateText": display_url(links["link"])},
        "textModulesData": [{"id": key, "header": label, "body": value} for key, label, value in rows if value],
        "linksModuleData": {"uris": [{"id": "profile", "uri": links["link"], "description": "Profile"}]},
    }
    if d["title"] and title != d["title"]:
        obj["subheader"] = _text(d["title"])
    if logo:
        obj["logo"] = logo
    if not obj["textModulesData"]:
        del obj["textModulesData"]
    return obj


def fingerprint(obj: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def _base() -> str:
    from .profiles import base_url
    return base_url()


# ---------------------------------------------------------------- the button

@bp.get("/dashboard/p/<slug>/google-wallet")
@login_required
def add(slug: str):
    user = current_user()
    if not offered_to(user["email"]):
        abort(404)
    row = repo.get_own_profile(db(), user["id"], slug)
    if not row:
        abort(404)
    if limited("wallet", str(user["id"])):
        return redirect("/dashboard/p/%s/share?wallet=busy#wallet" % slug)
    oid = object_id(row)
    obj = pass_object(row, oid, _base())
    try:
        _ensure_class()
        _put_object(obj)
    except WalletError as exc:
        log.warning("Google Wallet: profile %s could not be sent: %s", slug, exc)
        return redirect("/dashboard/p/%s/share?wallet=error#wallet" % slug)
    repo.save_wallet_pass(db(), oid, row["id"], fingerprint(obj))
    return redirect(save_url(oid, _base()))


# ---------------------------------------------------------------- keeping cards up to date

def sync() -> Dict[str, int]:
    """Send changed cards to Google and retire those of deleted profiles."""
    done = {"updated": 0, "retired": 0, "failed": 0}
    if not settings():
        return done
    base = _base()
    for row in repo.wallet_passes_to_check(db(), SYNC_BATCH):
        oid = row["object_id"]
        try:
            if row["profile_id"] is None:
                _request("PATCH", "/genericObject/" + oid, {"state": "EXPIRED"})
                repo.delete_wallet_pass(db(), oid)
                done["retired"] += 1
                continue
            obj = pass_object(row, oid, base)
            mark = fingerprint(obj)
            if mark != row["content_hash"]:
                _ensure_class()
                _put_object(obj)
                done["updated"] += 1
            repo.wallet_pass_synced(db(), oid, mark, "")
        except WalletError as exc:
            if row["profile_id"] is None and exc.status == 404:   # never reached Google: nothing to retire
                repo.delete_wallet_pass(db(), oid)
                continue
            done["failed"] += 1
            log.warning("Google Wallet: pass %s could not be updated: %s", oid, exc)
            repo.wallet_pass_synced(db(), oid, row["content_hash"], str(exc)[:300])
    if any(done.values()):
        log.info("Google Wallet: %(updated)s updated, %(retired)s retired, %(failed)s failed", done)
    return done


def start(app: Flask) -> None:
    if not settings(app):
        return

    def loop() -> None:
        wait = FIRST_SYNC
        while not stop.wait(wait):
            wait = SYNC_EVERY
            try:
                with app.test_request_context(base_url=app.config["PUBLIC_BASE_URL"] or "http://localhost"):
                    sync()
            except Exception:                      # for example the database restarting: try again next time
                log.exception("updating the Google Wallet cards failed")

    stop = threading.Event()
    threading.Thread(target=loop, name="google-wallet", daemon=True).start()

