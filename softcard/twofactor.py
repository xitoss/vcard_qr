"""Two-step sign-in (2FA) with an authenticator app, for users and admins.

Codes follow RFC 6238 (TOTP): HMAC-SHA1 over the 30-second time step, 6
digits, which every authenticator app understands (Google Authenticator,
Microsoft Authenticator, 1Password, ...). A code is accepted for one step
before and after the current one, for clocks that are a little off, and each
step works only once (the last used step is stored).

When it is switched on, the owner gets 10 recovery codes. Each works once,
instead of a code from the app, for a lost phone. Only their hashes are kept.

The secret itself is kept in the database (users.totp_secret,
admins.totp_secret): the server must know it to check the codes.

Both the site (auth.py) and the admin panel (admin.py) use these helpers.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import List, Optional, Tuple
from urllib.parse import quote

from . import repo

STEP = 30                    # seconds per code
DIGITS = 6
DRIFT = 1                    # steps accepted before and after the current one
RECOVERY_CODES = 10
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"     # no 0/o, 1/l/i
PENDING_TTL = 10 * 60        # time between the password and the code at sign-in
WRONG_PER_ACCOUNT = 10       # wrong codes per account in 15 minutes (also limited per IP)


def new_secret() -> str:
    """160 random bits, in base32 as authenticator apps expect it."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def otpauth_uri(secret: str, account: str, issuer: str) -> str:
    """What the QR code holds: the app adds an entry named "<issuer> (<account>)"."""
    return "otpauth://totp/%s:%s?secret=%s&issuer=%s&algorithm=SHA1&digits=%d&period=%d" % (
        quote(issuer), quote(account), secret, quote(issuer), DIGITS, STEP)


def grouped(secret: str) -> str:
    """The secret in groups of four, for typing it into an app by hand."""
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


def code_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** DIGITS).zfill(DIGITS)


def clean_code(value) -> str:
    """Digits only, or a recovery code in lower case without spaces."""
    if not isinstance(value, str):
        return ""
    text = value.strip().lower().replace(" ", "")
    digits = text.replace("-", "")
    return digits if digits.isdigit() else text


def matching_step(secret: str, code: str, last_step: int, now: Optional[float] = None) -> Optional[int]:
    """The time step this app code belongs to, if it is valid and newer than last_step."""
    if not secret or len(code) != DIGITS or not code.isdigit():
        return None
    current = int((time.time() if now is None else now) // STEP)
    for step in range(current - DRIFT, current + DRIFT + 1):
        if step > last_step and hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def new_recovery_codes() -> List[str]:
    return ["%s-%s" % ("".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4)),
                       "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4)))
            for _ in range(RECOVERY_CODES)]


def recovery_hash(key: str, code: str) -> str:
    """Hashed with the app's secret key, so a copy of the database alone doesn't reveal them."""
    plain = code.strip().lower().replace("-", "").replace(" ", "")
    return hmac.new(key.encode(), ("recovery:" + plain).encode(), hashlib.sha256).hexdigest()


def is_recovery_code(code: str) -> bool:
    plain = code.replace("-", "")
    return len(plain) == 8 and all(c in RECOVERY_ALPHABET for c in plain)


def check(state: dict, code: str, key: str) -> Tuple[str, Optional[object]]:
    """Which kind of code this is: ("app", step), ("recovery", hash) or ("", None) if it is wrong.

    state holds totp_secret, totp_last_step and totp_recovery (a list of hashes).
    The caller stores the result: the step as used, or the recovery code as spent.
    """
    step = matching_step(state.get("totp_secret") or "", code, state.get("totp_last_step") or 0)
    if step is not None:
        return "app", step
    if is_recovery_code(code):
        hashed = recovery_hash(key, code)
        if any(hmac.compare_digest(hashed, h) for h in state.get("totp_recovery") or []):
            return "recovery", hashed
    return "", None


def use(db, table: str, row_id: int, code: str, key: str) -> str:
    """Check a code and spend it: "app", "recovery", or "" if it is wrong or was already used.

    The database update is the real check, so the same code can't be used
    twice even by two requests at the same moment.
    """
    state = repo.two_factor_state(db, table, row_id)
    if not state or not state["totp_on_at"]:
        return ""
    kind, value = check(state, code, key)
    if kind == "app" and repo.two_factor_use_step(db, table, row_id, value):
        return "app"
    if kind == "recovery" and repo.two_factor_use_recovery(db, table, row_id, value):
        return "recovery"
    return ""

