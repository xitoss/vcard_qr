"""Sign in with Google: OpenID Connect authorization-code flow with PKCE.

  1. start_url() sends the browser to Google with a random state, nonce and
     PKCE challenge, which are kept in the (signed) session cookie.
  2. Google redirects back to /auth/google/callback with a one-time code.
  3. fetch_identity() exchanges the code for an ID token, server to server
     over HTTPS, and checks it: issuer, audience (our client id), expiry,
     nonce, and that Google has verified the email address.

The ID token comes straight from Google's token endpoint over TLS, so its
signature does not have to be checked again (Google's OpenID Connect guide
allows this for tokens received this way). Standard library only.
"""

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
FLOW_TTL = 600     # seconds the user has to finish signing in at Google


class GoogleError(Exception):
    """Sign-in with Google did not complete; the message is for the logs."""


@dataclass(frozen=True)
class Identity:
    sub: str          # Google's permanent account id
    email: str        # verified by Google, lower case
    name: str


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def start(client_id: str, redirect_uri: str) -> Dict[str, Any]:
    """New sign-in attempt: returns {"url": ..., "flow": <data to keep in the session>}."""
    state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return {"url": AUTH_URL + "?" + urllib.parse.urlencode(params),
            "flow": {"state": state, "nonce": nonce, "verifier": verifier, "at": int(time.time())}}


def check_state(flow: Any, state: Any) -> None:
    if not isinstance(flow, dict) or not isinstance(state, str):
        raise GoogleError("no sign-in in progress")
    if not secrets.compare_digest(str(flow.get("state", "")), state):
        raise GoogleError("state mismatch")
    if time.time() - int(flow.get("at", 0)) > FLOW_TTL:
        raise GoogleError("sign-in took too long")


def _post_form(url: str, fields: Dict[str, str]) -> Dict[str, Any]:
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded",
                                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise GoogleError("token endpoint answered %s: %s" % (exc.code, exc.read()[:300])) from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise GoogleError("token endpoint unreachable: %s" % exc) from exc


def _claims(id_token: str) -> Dict[str, Any]:
    try:
        payload = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError) as exc:
        raise GoogleError("malformed ID token") from exc


def verify_claims(claims: Dict[str, Any], client_id: str, nonce: str) -> Identity:
    if claims.get("iss") not in ISSUERS:
        raise GoogleError("wrong issuer")
    aud = claims.get("aud")
    if aud != client_id and not (isinstance(aud, list) and client_id in aud):
        raise GoogleError("wrong audience")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < time.time() - 60:
        raise GoogleError("ID token expired")
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise GoogleError("nonce mismatch")
    email = claims.get("email")
    if not isinstance(email, str) or "@" not in email or not claims.get("sub"):
        raise GoogleError("no email in ID token")
    if claims.get("email_verified") not in (True, "true"):
        raise UnverifiedEmail(email)
    return Identity(sub=str(claims["sub"]), email=email.strip().lower(), name=str(claims.get("name") or ""))


class UnverifiedEmail(GoogleError):
    """Google has not verified this account's email address, so it proves nothing."""


def fetch_identity(code: str, flow: Dict[str, Any], client_id: str, client_secret: str,
                   redirect_uri: str) -> Identity:
    tokens = _post_form(TOKEN_URL, {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": flow["verifier"],
    })
    if not isinstance(tokens.get("id_token"), str):
        raise GoogleError("no ID token in the response")
    return verify_claims(_claims(tokens["id_token"]), client_id, flow["nonce"])
