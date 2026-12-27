"""Accounts: registration, email verification, Google sign-in, login,
password reset and account settings.

Sessions are Flask's signed cookies (HttpOnly, SameSite=Lax, Secure over
HTTPS) holding the user id and the account's session epoch. Changing the
password bumps the epoch, which logs out every other device.
Passwords are hashed with scrypt (werkzeug.security).

Sign-in methods and how they meet (same email address = same account):
  * Email + password: the account starts unverified and must enter a 6-digit
    code sent by email before it can use the app. Registering again with the
    email of a never-verified account takes that account over.
  * Google: only Google accounts whose email Google has verified. A Google
    sign-in with the email of an existing account connects Google to it
    (and removes the password of a never-verified account, which may have
    been set by someone else). New Google users confirm the Terms first.
  * A Google-only account has no password: logging in with a password tells
    the user to use Google; "Forgot password" emails a link to set one.

Two-step sign-in (twofactor.py), when the user switched it on: after the
password or Google, the session holds only a pending sign-in ("mfa") until a
code from the authenticator app (or a recovery code) is entered on
/login/two-factor. A password reset link doesn't skip it.

Changing the email address needs the password and a code sent to the new
address. The old address gets a notice with a link that undoes the change
(EMAIL_UNDO_DAYS), in case somebody else did it. Both disconnect Google.
"""

import datetime as dt
import functools
import hashlib
import hmac
import secrets
import time
from typing import Any, Callable, Dict, Optional
from urllib.parse import quote

from flask import (Blueprint, abort, current_app, g, jsonify, redirect, render_template, request,
                   session)
from werkzeug.security import check_password_hash, generate_password_hash

from . import google, referrals, repo, twofactor, usage
from .mailer import send_email
from .plans import plan_info
from .validation import EMAIL_RE, ValidationError

bp = Blueprint("auth", __name__)

PASSWORD_MIN, PASSWORD_MAX = 8, 128
VERIFY_TTL = 15 * 60            # a verification code is valid for 15 minutes
VERIFY_MAX_ATTEMPTS = 5         # wrong guesses before a new code is needed
RESET_TTL = 60 * 60             # a password link is valid for 1 hour
EMAIL_UNDO_DAYS = 3             # the old address can undo a change of address
RESEND_AFTER = 60               # seconds before another code or link can be sent
GOOGLE_SIGNUP_TTL = 15 * 60     # time to confirm the Terms after signing in with Google
# Compared against when an email is unknown, so both cases take the same time.
_DUMMY_HASH = generate_password_hash("timing-equaliser-not-a-real-password")


def db():
    return current_app.extensions["softcard.db"]


def api_error(message: str, status: int, field: str = ""):
    body = {"error": message}
    if field:
        body["field"] = field
    return jsonify(body), status


# ---------------------------------------------------------------- sessions

def current_user() -> Optional[Dict[str, Any]]:
    """The logged-in account (verified or not), or None."""
    if "user" not in g:
        g.user = None
        uid = session.get("uid")
        if isinstance(uid, int):
            user = repo.get_user(db(), uid)
            if user and user["session_epoch"] == session.get("epoch") and not user["disabled_at"]:
                user["plan_info"] = plan_info(user["plan"], repo.current_subscription(db(), uid))
                user["verified"] = user["email_verified_at"] is not None
                user["has_password"] = user["password_hash"] is not None
                user["has_google"] = user["google_sub"] is not None
                g.user = user
            else:
                session.clear()
    return g.user


def login_session(user: Dict[str, Any]) -> None:
    session.clear()
    session.permanent = True
    session["uid"] = user["id"]
    session["epoch"] = user["session_epoch"]
    g.pop("user", None)


def start_login(user: Dict[str, Any], next_url: Optional[str]) -> Optional[str]:
    """Sign in after the password or Google. With two-step sign-in on, only a
    pending sign-in starts, and the answer is the page that asks for the code."""
    if user.get("totp_on_at"):
        session.clear()
        session["mfa"] = {"uid": user["id"], "epoch": user["session_epoch"], "next": safe_next(next_url),
                          "at": int(time.time())}
        return "/login/two-factor"
    repo.record_login(db(), user["id"])
    login_session(user)
    return None


def pending_two_factor() -> Optional[Dict[str, Any]]:
    """The account waiting for its code, while the pending sign-in is fresh."""
    pending = session.get("mfa")
    if not isinstance(pending, dict) or not isinstance(pending.get("uid"), int) \
            or time.time() - (pending.get("at") or 0) > twofactor.PENDING_TTL:
        return None
    user = repo.get_user(db(), pending["uid"])
    if not user or user["session_epoch"] != pending.get("epoch") or user["disabled_at"] or not user["totp_on_at"]:
        return None
    return user


def safe_next(target: Optional[str]) -> str:
    """Only allow local redirect targets."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/dashboard"


def login_required(view=None, *, verified: bool = True):
    """For pages: redirect anonymous visitors to the login page, and accounts
    that have not confirmed their email to the verification page."""
    if view is None:
        return functools.partial(login_required, verified=verified)

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect("/login?next=" + quote(request.full_path.rstrip("?"), safe="/"))
        if verified and not user["verified"]:
            return redirect("/verify-email")
        return view(*args, **kwargs)
    return wrapper


def api_login_required(view=None, *, verified: bool = True):
    """For the JSON API: 401 for anonymous requests, 403 before email verification."""
    if view is None:
        return functools.partial(api_login_required, verified=verified)

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return api_error("Please log in again.", 401)
        if verified and not user["verified"]:
            body = {"error": "Please confirm your email address first.", "redirect": "/verify-email"}
            return jsonify(body), 403
        return view(*args, **kwargs)
    return wrapper


def client_ip() -> str:
    return request.remote_addr or "unknown"


def limited(name: str, key: str) -> bool:
    """True if the rate limit `name` is exhausted for `key`."""
    return not current_app.extensions["softcard.limits"][name].allow(key)


def _limits(name: str):
    return current_app.extensions["softcard.limits"][name]


def code_tries_left(user_id: int) -> bool:
    """Wrong two-step codes (and passwords on those forms) are limited per IP and per account."""
    return not (_limits("two_factor").full(client_ip()) or _limits("two_factor_account").full("user:%d" % user_id))


def count_wrong_code(user_id: int) -> None:
    _limits("two_factor").allow(client_ip())
    _limits("two_factor_account").allow("user:%d" % user_id)


# -------------------------------------------------------------- validation

def clean_email(value: Any) -> str:
    email = value.strip().lower() if isinstance(value, str) else ""
    if not email:
        raise ValidationError("Enter your email address.", "email")
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise ValidationError("Enter a valid email address, for example name@company.com.", "email")
    return email


def check_new_password(value: Any, email: str = "", field: str = "password") -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError("Choose a password.", field)
    if len(value) < PASSWORD_MIN:
        raise ValidationError("Use at least %d characters for your password." % PASSWORD_MIN, field)
    if len(value) > PASSWORD_MAX:
        raise ValidationError("Use at most %d characters for your password." % PASSWORD_MAX, field)
    if email and value.strip().lower() == email:
        raise ValidationError("Your password must be different from your email address.", field)
    return value


def password_ok(user: Optional[Dict[str, Any]], password: Any) -> bool:
    if not isinstance(password, str) or not password or len(password) > PASSWORD_MAX:
        check_password_hash(_DUMMY_HASH, "x")
        return False
    if not user or not user["password_hash"]:
        check_password_hash(_DUMMY_HASH, password)
        return False
    return check_password_hash(user["password_hash"], password)


# ------------------------------------------------------ emailed codes/links

def _code_hash(user_id: int, code: str) -> str:
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, ("verify:%d:%s" % (user_id, code)).encode(), hashlib.sha256).hexdigest()


def _change_hash(user_id: int, email: str, code: str) -> str:
    return _code_hash(user_id, "%s:%s" % (email, code))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now_text() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y, %H:%M")


def send_verification_code(user: Dict[str, Any]) -> bool:
    """Email a new code. If sending fails, the code is dropped (so the user can
    retry at once) and the verification page says so until a send succeeds."""
    code = "%06d" % secrets.randbelow(1000000)
    repo.create_email_token(db(), user["id"], "verify", _code_hash(user["id"], code), VERIFY_TTL)
    sent = send_email(user["email"], "verify_email", code=code, minutes=VERIFY_TTL // 60)
    if sent:
        session.pop("verify_unsent", None)
    else:
        repo.delete_email_tokens(db(), user["id"], "verify")
        session["verify_unsent"] = True
    return sent


def base_url() -> str:
    return (current_app.config["PUBLIC_BASE_URL"] or request.host_url).rstrip("/")


def send_password_link(user: Dict[str, Any]) -> bool:
    """A reset link, or for a Google-only account a link to set a first password."""
    token = secrets.token_urlsafe(32)
    repo.create_email_token(db(), user["id"], "reset", _token_hash(token), RESET_TTL)
    kind = "password_set" if user["google_sub"] and not user["password_hash"] else "password_reset"
    sent = send_email(user["email"], kind, url=base_url() + "/reset-password?token=" + quote(token),
                      minutes=RESET_TTL // 60, has_google=user["google_sub"] is not None)
    if not sent:
        repo.delete_email_tokens(db(), user["id"], "reset")     # no cooldown for a link that never left
    return sent


def recently_sent(user_id: int, purpose: str) -> int:
    """Seconds to wait before another code/link may be sent (0 = may send now)."""
    token = repo.get_email_token(db(), user_id, purpose)
    return max(0, RESEND_AFTER - token["age"]) if token else 0


def google_enabled() -> bool:
    return bool(current_app.config["GOOGLE_CLIENT_ID"] and current_app.config["GOOGLE_CLIENT_SECRET"])



# ------------------------------------------------------------------- pages

LOGIN_ERRORS = {
    "google": "Google sign-in didn't complete. Please try again.",
    "google_expired": "Signing in with Google took too long. Please try again.",
    "google_unverified": "Google hasn't verified the email address of that Google account, so it can't be used "
                         "here. Log in with your email and password instead.",
    "two_factor": "Signing in took too long. Please log in again.",
    "google_other": "This email address is already connected to a different Google account.",
    "suspended": "This account has been suspended for breaking the Terms of Use. To appeal, email {support}.",
    "blocked": "This email address can't be used to create an account. If you think this is a mistake, "
               "contact {support}.",
}


@bp.get("/login")
def login_page():
    if current_user():
        return redirect(safe_next(request.args.get("next")))
    error = LOGIN_ERRORS.get(request.args.get("error", ""), "")
    return render_template("auth/login.html", next=safe_next(request.args.get("next")), google=google_enabled(),
                           error=error.format(support=current_app.config["SUPPORT_EMAIL"]))


@bp.get("/login/two-factor")
def two_factor_page():
    if current_user():
        return redirect("/dashboard")
    if not pending_two_factor():
        return redirect("/login?error=two_factor")
    return render_template("auth/two_factor.html")


@bp.get("/register")
def register_page():
    if current_user():
        return redirect("/dashboard")
    return render_template("auth/register.html", google=google_enabled())


@bp.get("/verify-email")
@login_required(verified=False)
def verify_page():
    user = current_user()
    if user["verified"]:
        return redirect("/dashboard")
    return render_template("auth/verify.html", email=user["email"], wait=recently_sent(user["id"], "verify"),
                           minutes=VERIFY_TTL // 60, unsent=session.get("verify_unsent", False))


@bp.get("/forgot-password")
def forgot_page():
    user = current_user()
    return render_template("auth/forgot.html", email=user["email"] if user else "")


@bp.get("/reset-password")
def reset_page():
    token = request.args.get("token", "")
    user = repo.user_for_reset_token(db(), _token_hash(token)) if 20 <= len(token) <= 100 else None
    if user and user["disabled_at"]:
        user = None
    return render_template("auth/reset.html", token=token if user else "", account=user)


@bp.get("/restore-email")
def restore_email_page():
    """The link in the notice to the old address. Opening it changes nothing yet, because mail scanners open links."""
    token = request.args.get("token", "")
    return render_template("auth/restore_email.html", token=token, target=repo.email_undo(db(), _token_hash(token)),
                           days=EMAIL_UNDO_DAYS)


ACCOUNT_CREDIT_ROWS = 3          # the newest credit entries on the account page
CREDIT_PAGE_ROWS = 500           # on its Transactions page


@bp.get("/account")
@login_required
def account_page():
    from . import billing, pricing      # billing imports this module
    user = current_user()
    change = repo.get_email_token(db(), user["id"], "email")
    return render_template("app/account.html", user=user, undo_days=EMAIL_UNDO_DAYS,
                           pending_email=change["new_email"] if change and not change["expired"] else "", billing=billing.page_context(user),
                           profile_count=repo.count_profiles(db(), user["id"]), news=repo.wants_news(db(), user["id"]),
                           upgrade_url=current_app.config["UPGRADE_URL"], google=google_enabled(),
                           recovery_left=repo.two_factor_recovery_left(db(), "users", user["id"])
                           if user["totp_on_at"] else 0,
                           credits=usage.credits(user), credit_history=repo.own_credit_history(db(), user["id"], ACCOUNT_CREDIT_ROWS),
                           packs=pricing.credit_packs() if current_app.config.get("PADDLE_CLIENT_TOKEN") else [],
                           invite_link=referrals.link_of(user["id"]), invites=referrals.stats(user["id"]))


@bp.get("/account/credits")
@login_required
def credits_page():
    """Every credit entry of the account: the Transactions button of Account > Credits."""
    user = current_user()
    return render_template("app/credits.html", user=user, credits=usage.credits(user),
                           credit_history=repo.own_credit_history(db(), user["id"], CREDIT_PAGE_ROWS),
                           limit=CREDIT_PAGE_ROWS)


# ----------------------------------------------------------- Google pages

def _google_redirect_uri() -> str:
    base = current_app.config["PUBLIC_BASE_URL"] or request.host_url
    return base.rstrip("/") + "/auth/google/callback"


@bp.get("/auth/google")
def google_start():
    if not google_enabled():
        abort(404)
    attempt = google.start(current_app.config["GOOGLE_CLIENT_ID"], _google_redirect_uri())
    attempt["flow"]["next"] = safe_next(request.args.get("next"))
    session["google_flow"] = attempt["flow"]
    return redirect(attempt["url"])


@bp.get("/auth/google/callback")
def google_callback():
    if not google_enabled():
        abort(404)
    flow = session.pop("google_flow", None)
    log = current_app.logger
    if request.args.get("error"):            # the user cancelled at Google
        return redirect("/login")
    try:
        google.check_state(flow, request.args.get("state"))
        identity = google.fetch_identity(request.args.get("code", ""), flow, current_app.config["GOOGLE_CLIENT_ID"],
                                         current_app.config["GOOGLE_CLIENT_SECRET"], _google_redirect_uri())
    except google.UnverifiedEmail:
        return redirect("/login?error=google_unverified")
    except google.GoogleError as exc:
        log.warning("Google sign-in failed: %s", exc)
        return redirect("/login?error=" + ("google_expired" if "too long" in str(exc) else "google"))

    next_url = flow.get("next") or "/dashboard"
    user = repo.get_user_by_google_sub(db(), identity.sub)
    if not user:
        user = repo.get_user_by_email(db(), identity.email)
        if user and user["google_sub"]:
            return redirect("/login?error=google_other")
        if user and not user["disabled_at"]:
            password_removed = user["email_verified_at"] is None and user["password_hash"] is not None
            user = repo.link_google(db(), user["id"], identity.sub)
            log.info("connected Google to user %s%s", user["id"], " (unverified password removed)"
                     if password_removed else "")
            send_email(user["email"], "google_linked", when=_now_text(), password_removed=password_removed)
    if user and user["disabled_at"]:
        return redirect("/login?error=suspended")
    if user:
        return redirect(start_login(user, next_url) or safe_next(next_url))

    # A new account: blocked emails stop here; others confirm the Terms first.
    if repo.is_email_blocked(db(), identity.email):
        return redirect("/login?error=blocked")
    session.clear()
    session["google_signup"] = {"sub": identity.sub, "email": identity.email, "name": identity.name,
                                "at": int(dt.datetime.now().timestamp())}
    return redirect("/auth/google/finish")


def _pending_google_signup() -> Optional[Dict[str, Any]]:
    pending = session.get("google_signup")
    if not isinstance(pending, dict):
        return None
    if dt.datetime.now().timestamp() - int(pending.get("at", 0)) > GOOGLE_SIGNUP_TTL:
        session.pop("google_signup", None)
        return None
    return pending


@bp.get("/auth/google/finish")
def google_finish_page():
    pending = _pending_google_signup()
    if not pending:
        return redirect("/register")
    return render_template("auth/google_finish.html", pending=pending)


# --------------------------------------------------------------------- API

@bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    if limited("register", client_ip()):
        return api_error("Too many new accounts from your network. Please try again later.", 429)
    try:
        email = clean_email(data.get("email"))
        password = check_new_password(data.get("password"), email)
        if data.get("accept_terms") is not True:
            raise ValidationError("Please confirm that you are 16 or older and accept the Terms of Use "
                                  "and Privacy Policy.", "accept_terms")
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if repo.is_email_blocked(db(), email):
        current_app.logger.info("registration refused for a blocked email")
        return api_error("This email address can't be used to create an account. If you think this is a "
                         "mistake, contact %s." % current_app.config["SUPPORT_EMAIL"], 403, "email")
    password_hash = generate_password_hash(password)
    existing = repo.get_user_by_email(db(), email)
    if existing and existing["email_verified_at"] is None and not existing["disabled_at"]:
        user = repo.restart_unverified(db(), existing["id"], password_hash)
    elif existing:
        user = None
    else:
        user = repo.create_user(db(), email, password_hash)
    if not user:
        return api_error("An account with this email already exists. Log in instead.", 409, "email")
    _save_signup_source(user["id"])
    login_session(user)
    sent = send_verification_code(user)
    current_app.logger.info("registered user %s, verification code %s", user["id"], "sent" if sent else "NOT sent")
    return jsonify(redirect="/verify-email"), 201


def _save_signup_source(user_id: int) -> None:
    """Where the new account came from (analytics.py). A failure never stops the sign-up."""
    from . import analytics
    try:
        analytics.save_signup(user_id)
    except Exception:
        current_app.logger.exception("could not save where user %s came from", user_id)


@bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    if limited("login", client_ip()):
        return api_error("Too many login attempts. Please wait a few minutes and try again.", 429)
    email = data.get("email").strip().lower() if isinstance(data.get("email"), str) else ""
    user = repo.get_user_by_email(db(), email) if email else None
    if user and not user["password_hash"]:
        password_ok(None, data.get("password"))        # same timing as a wrong password
        if not user["google_sub"]:                     # taken back with restore_email()
            return api_error("This account needs a new password. Use “Forgot password?” to choose one.", 400, "password")
        return api_error("This account signs in with Google. Choose “Continue with Google”, or use “Forgot "
                         "password?” to set a password.", 400, "password")
    if not password_ok(user, data.get("password")):
        return api_error("The email or password is incorrect.", 401, "password")
    if user["disabled_at"]:
        return api_error(LOGIN_ERRORS["suspended"].format(support=current_app.config["SUPPORT_EMAIL"]), 403)
    step = start_login(user, data.get("next"))
    if step:
        return jsonify(redirect=step)
    if user["email_verified_at"] is None:
        token = repo.get_email_token(db(), user["id"], "verify")
        if not token or token["expired"]:
            send_verification_code(user)
        return jsonify(redirect="/verify-email")
    return jsonify(redirect=safe_next(data.get("next")))


@bp.post("/api/auth/two-factor")
def two_factor_login():
    user = pending_two_factor()
    if not user:
        return jsonify(error=LOGIN_ERRORS["two_factor"], redirect="/login?error=two_factor"), 400
    if not code_tries_left(user["id"]):
        return api_error("Too many wrong codes. Please wait 15 minutes and try again.", 429)
    code = twofactor.clean_code((request.get_json(silent=True) or {}).get("code"))
    if not code:
        return api_error("Enter the 6-digit code from your authenticator app.", 400, "code")
    kind = twofactor.use(db(), "users", user["id"], code, current_app.config["SECRET_KEY"])
    if not kind:
        count_wrong_code(user["id"])
        return api_error("That code isn't right, or it was already used. Try the newest code in your app.",
                         400, "code")
    next_url = session["mfa"].get("next")
    repo.record_login(db(), user["id"])
    login_session(user)
    if kind == "recovery":
        current_app.logger.info("user %s signed in with a recovery code", user["id"])
        send_email(user["email"], "two_factor", change="recovery", when=_now_text(),
                   left=repo.two_factor_recovery_left(db(), "users", user["id"]))
    if user["email_verified_at"] is None:
        return jsonify(redirect="/verify-email")
    return jsonify(redirect=safe_next(next_url))


@bp.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(redirect="/")


def _check_code(user_id: int, purpose: str, hashed: Callable[[Dict[str, Any], str], str]) -> Dict[str, Any]:
    """The emailed code in this request. Returns its token, or raises ValidationError."""
    sent = (request.get_json(silent=True) or {}).get("code")
    code = "".join(ch for ch in sent if ch in "0123456789") if isinstance(sent, str) else ""
    if len(code) != 6:
        raise ValidationError("Enter the 6-digit code from the email.", "code")
    token = repo.get_email_token(db(), user_id, purpose)
    if not token or token["expired"]:
        raise ValidationError("This code has expired. Send a new one.", "code")
    if token["attempts"] >= VERIFY_MAX_ATTEMPTS:
        raise ValidationError("Too many wrong codes. Send a new one.", "code")
    if not hmac.compare_digest(token["token_hash"], hashed(token, code)):
        repo.count_token_attempt(db(), token["id"])
        left = VERIFY_MAX_ATTEMPTS - token["attempts"] - 1
        raise ValidationError("That code isn't right. %s" % ("%d attempt%s left." % (left, "" if left == 1 else "s")
                                                             if left else "Send a new code."), "code")
    return token


@bp.post("/api/auth/verify")
@api_login_required(verified=False)
def verify_email():
    user = current_user()
    if user["verified"]:
        return jsonify(redirect="/dashboard")
    if limited("verify", client_ip()):
        return api_error("Too many attempts. Please wait a few minutes and try again.", 429)
    try:
        _check_code(user["id"], "verify", lambda token, code: _code_hash(user["id"], code))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    repo.mark_email_verified(db(), user["id"])
    current_app.logger.info("user %s verified their email", user["id"])
    return jsonify(redirect="/dashboard")


@bp.post("/api/auth/verify/resend")
@api_login_required(verified=False)
def resend_code():
    user = current_user()
    if user["verified"]:
        return jsonify(redirect="/dashboard")
    wait = recently_sent(user["id"], "verify")
    if wait:
        return api_error("Please wait %d seconds before asking for another code." % wait, 429)
    if limited("email", client_ip()) or limited("email", "user:%d" % user["id"]):
        return api_error("Too many emails requested. Please try again later.", 429)
    if not send_verification_code(user):
        return api_error("We couldn't send the email right now. Please try again in a few minutes.", 503)
    return jsonify(ok=True, wait=RESEND_AFTER)


@bp.post("/api/auth/forgot")
def forgot_password():
    """Always answers the same, so nobody can find out which emails have an account."""
    data = request.get_json(silent=True) or {}
    try:
        email = clean_email(data.get("email"))
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    if limited("email", client_ip()):
        return api_error("Too many emails requested. Please try again later.", 429)
    user = repo.get_user_by_email(db(), email)
    if user and not user["disabled_at"] and not recently_sent(user["id"], "reset") \
            and not limited("email", "user:%d" % user["id"]):
        send_password_link(user)
        current_app.logger.info("password link sent to user %s", user["id"])
    return jsonify(ok=True)


@bp.post("/api/auth/reset")
def reset_password():
    data = request.get_json(silent=True) or {}
    token = data.get("token") if isinstance(data.get("token"), str) else ""
    user = repo.user_for_reset_token(db(), _token_hash(token)) if 20 <= len(token) <= 100 else None
    if not user or user["disabled_at"]:
        return api_error("This link has expired or has already been used. Ask for a new one.", 400)
    try:
        password = check_new_password(data.get("password"), user["email"])
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    was_set = user["password_hash"] is None
    user = repo.reset_password(db(), user["id"], generate_password_hash(password))
    send_email(user["email"], "password_changed", when=_now_text(), was_set=was_set)
    current_app.logger.info("user %s %s their password with an emailed link", user["id"],
                            "set" if was_set else "reset")
    return jsonify(redirect=start_login(user, "/dashboard") or "/dashboard")


@bp.post("/api/auth/google/finish")
def google_finish():
    pending = _pending_google_signup()
    if not pending:
        return api_error("Signing in with Google took too long. Please start again.", 400)
    if (request.get_json(silent=True) or {}).get("accept_terms") is not True:
        return api_error("Please confirm that you are 16 or older and accept the Terms of Use and Privacy "
                         "Policy.", 400, "accept_terms")
    if repo.is_email_blocked(db(), pending["email"]):
        return api_error(LOGIN_ERRORS["blocked"].format(support=current_app.config["SUPPORT_EMAIL"]), 403)
    user = repo.create_user(db(), pending["email"], None, google_sub=pending["sub"])
    if not user:       # the email registered in the meantime: start over, which links the accounts
        session.pop("google_signup", None)
        return api_error("An account with this email was just created. Please sign in with Google again.", 409)
    _save_signup_source(user["id"])
    current_app.logger.info("registered user %s with Google", user["id"])
    login_session(user)
    return jsonify(redirect="/dashboard"), 201


@bp.post("/api/account/password")
@api_login_required
def change_password():
    user = current_user()
    if not user["has_password"]:
        return api_error("Your account doesn't have a password yet. Use “Email me a link” to set one.", 400)
    data = request.get_json(silent=True) or {}
    if not password_ok(user, data.get("current_password")):
        return api_error("Your current password is incorrect.", 400, "current_password")
    try:
        password = check_new_password(data.get("new_password"), user["email"], "new_password")
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    updated = repo.set_password(db(), user["id"], generate_password_hash(password))
    login_session(updated)          # keep this device logged in, every other one is logged out
    send_email(user["email"], "password_changed", when=_now_text(), was_set=False)
    return jsonify(ok=True)


# ------------------------------------------------------- two-step sign-in

def _two_factor_proof(user: Dict[str, Any], data: Dict[str, Any], code_needed: bool):
    """The password (if the account has one) and, once it is on, a current code.
    Returns an error response, or None when both are right."""
    if not code_tries_left(user["id"]):
        return api_error("Too many wrong tries. Please wait 15 minutes and try again.", 429)
    if user["has_password"] and not password_ok(user, data.get("password")):
        count_wrong_code(user["id"])
        return api_error("Your password is incorrect.", 400, "password")
    if code_needed:
        code = twofactor.clean_code(data.get("code"))
        if not code or not twofactor.use(db(), "users", user["id"], code, current_app.config["SECRET_KEY"]):
            count_wrong_code(user["id"])
            return api_error("That code isn't right, or it was already used. Enter the newest code from your "
                             "app, or a recovery code.", 400, "code")
    return None


def _keep_this_device(epoch: int) -> None:
    session["epoch"] = epoch
    g.pop("user", None)


@bp.post("/api/account/two-factor/start")
@api_login_required
def two_factor_start():
    user = current_user()
    if user["totp_on_at"]:
        return api_error("Two-step sign-in is already on.", 400)
    problem = _two_factor_proof(user, request.get_json(silent=True) or {}, code_needed=False)
    if problem:
        return problem
    secret = twofactor.new_secret()
    repo.two_factor_start(db(), "users", user["id"], secret)
    return jsonify(uri=twofactor.otpauth_uri(secret, user["email"], "Softcard"), secret=twofactor.grouped(secret))


@bp.post("/api/account/two-factor/enable")
@api_login_required
def two_factor_enable():
    user = current_user()
    if not code_tries_left(user["id"]):
        return api_error("Too many wrong codes. Please wait 15 minutes and try again.", 429)
    state = repo.two_factor_state(db(), "users", user["id"])
    if state["totp_on_at"]:
        return api_error("Two-step sign-in is already on.", 400)
    if not state["totp_secret"]:
        return api_error("Please start again.", 400)
    step = twofactor.matching_step(state["totp_secret"], twofactor.clean_code(
        (request.get_json(silent=True) or {}).get("code")), 0)
    if step is None:
        count_wrong_code(user["id"])
        return api_error("That code isn't right. Check that your phone's time is set automatically, and enter the "
                         "newest code.", 400, "code")
    codes = twofactor.new_recovery_codes()
    key = current_app.config["SECRET_KEY"]
    epoch = repo.two_factor_enable(db(), "users", user["id"], step, [twofactor.recovery_hash(key, c) for c in codes])
    if epoch is None:
        return api_error("Please start again.", 400)
    _keep_this_device(epoch)
    current_app.logger.info("user %s switched on two-step sign-in", user["id"])
    send_email(user["email"], "two_factor", change="on", when=_now_text())
    return jsonify(codes=codes)


@bp.post("/api/account/two-factor/codes")
@api_login_required
def two_factor_codes():
    user = current_user()
    if not user["totp_on_at"]:
        return api_error("Two-step sign-in is off.", 400)
    problem = _two_factor_proof(user, request.get_json(silent=True) or {}, code_needed=True)
    if problem:
        return problem
    codes = twofactor.new_recovery_codes()
    key = current_app.config["SECRET_KEY"]
    repo.two_factor_new_codes(db(), "users", user["id"], [twofactor.recovery_hash(key, c) for c in codes])
    send_email(user["email"], "two_factor", change="codes", when=_now_text())
    return jsonify(codes=codes)


@bp.post("/api/account/two-factor/disable")
@api_login_required
def two_factor_disable():
    user = current_user()
    if not user["totp_on_at"]:
        return api_error("Two-step sign-in is already off.", 400)
    problem = _two_factor_proof(user, request.get_json(silent=True) or {}, code_needed=True)
    if problem:
        return problem
    epoch = repo.two_factor_disable(db(), "users", user["id"])
    if epoch is not None:
        _keep_this_device(epoch)
        current_app.logger.info("user %s switched off two-step sign-in", user["id"])
        send_email(user["email"], "two_factor", change="off", when=_now_text(), google=user["has_google"])
    return jsonify(ok=True)


def _address_problem(email: str, user_id: int) -> str:
    """Why this account can't get this address, or ""."""
    other = repo.get_user_by_email(db(), email)
    if other and other["id"] != user_id and (other["email_verified_at"] or other["disabled_at"]):
        return "Another account already uses this email address."
    if repo.is_email_blocked(db(), email):
        return ("This email address can't be used for an account. If you think this is a mistake, contact %s."
                % current_app.config["SUPPORT_EMAIL"])
    return ""


@bp.post("/api/account/email")
@api_login_required
def change_email():
    """Step 1: email a code to the new address."""
    user = current_user()
    if not user["has_password"]:
        return api_error("Set a password first. You need it to log in with your new email address.", 400)
    data = request.get_json(silent=True) or {}
    if limited("login", client_ip()):
        return api_error("Too many attempts. Please wait a few minutes and try again.", 429)
    try:
        email = clean_email(data.get("email"))
    except ValidationError as exc:
        return api_error(exc.message, 400, "new_email")
    if email == user["email"]:
        return api_error("This is already your email address.", 400, "new_email")
    if not password_ok(user, data.get("password")):
        return api_error("The password is incorrect.", 400, "email_password")
    problem = _address_problem(email, user["id"])
    if problem:
        return api_error(problem, 409, "new_email")
    wait = recently_sent(user["id"], "email")
    if wait:
        return api_error("We just sent you a code. Please wait %d seconds to ask for another one." % wait, 429)
    if limited("email", client_ip()) or limited("email", "user:%d" % user["id"]):
        return api_error("Too many emails requested. Please try again later.", 429)
    code = "%06d" % secrets.randbelow(1000000)
    repo.create_email_token(db(), user["id"], "email", _change_hash(user["id"], email, code), VERIFY_TTL, email)
    if not send_email(email, "email_change", code=code, minutes=VERIFY_TTL // 60):
        repo.delete_email_tokens(db(), user["id"], "email")
        return api_error("We couldn't send the email right now. Please try again in a few minutes.", 503)
    return jsonify(ok=True, email=email)


@bp.post("/api/account/email/confirm")
@api_login_required
def confirm_email_change():
    """Step 2: the code proves that the new address belongs to the user."""
    from . import billing      # billing imports this module
    user = current_user()
    if limited("verify", client_ip()):
        return api_error("Too many attempts. Please wait a few minutes and try again.", 429)
    try:
        token = _check_code(user["id"], "email", lambda t, code: _change_hash(user["id"], t["new_email"], code))
    except ValidationError as exc:
        return api_error(exc.message, 400, "email_code")
    email, undo = token["new_email"], secrets.token_urlsafe(32)
    problem = _address_problem(email, user["id"])
    updated = None if problem else repo.change_email(db(), user["id"], user["email"], email, _token_hash(undo),
                                                     EMAIL_UNDO_DAYS * 86400)
    if not updated:
        return api_error(problem or "Another account already uses this email address.", 409, "email_code")
    login_session(updated)          # this device stays logged in, every other one is logged out
    send_email(user["email"], "email_changed", new_email=email, when=_now_text(), days=EMAIL_UNDO_DAYS,
               url=base_url() + "/restore-email?token=" + quote(undo))
    current_app.logger.info("user %s changed their email address", user["id"])
    return jsonify(ok=True, email=email, receipts=billing.move_receipts(user["id"], email))


@bp.post("/api/auth/restore-email")
def restore_email():
    """Undo a change of address with the link sent to the old one. A new password is chosen next."""
    from . import billing
    token = (request.get_json(silent=True) or {}).get("token")
    if limited("verify", client_ip()):
        return api_error("Too many attempts. Please wait a few minutes and try again.", 429)
    support = current_app.config["SUPPORT_EMAIL"]
    if not isinstance(token, str) or not repo.email_undo(db(), _token_hash(token)):
        return api_error("This link has expired or has already been used. Write to %s." % support, 400)
    reset = secrets.token_urlsafe(32)
    user = repo.undo_email(db(), _token_hash(token), _token_hash(reset), RESET_TTL)
    if not user:
        return api_error("Another account uses your old address now. Write to %s." % support, 409)
    session.clear()
    current_app.logger.warning("user %s took their account back after a change of the email address", user["id"])
    billing.move_receipts(user["id"], user["email"])
    return jsonify(redirect="/reset-password?token=" + quote(reset))


@bp.post("/api/account/password-link")
@api_login_required
def email_password_link():
    """Email the logged-in user a link to set (or reset) their password."""
    user = current_user()
    wait = recently_sent(user["id"], "reset")
    if wait:
        return api_error("We just sent you a link. Please wait %d seconds to ask again." % wait, 429)
    if limited("email", "user:%d" % user["id"]):
        return api_error("Too many emails requested. Please try again later.", 429)
    if not send_password_link(user):
        return api_error("We couldn't send the email right now. Please try again in a few minutes.", 503)
    return jsonify(ok=True)


# ------------------------------------------------------- account picture

@bp.get("/account/picture.jpg")
@login_required(verified=False)
def account_picture():
    """The account picture, only for the account itself (the header's account menu)."""
    jpeg = repo.get_avatar(db(), current_user()["id"])
    if jpeg is None:
        abort(404)
    resp = current_app.response_class(jpeg, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable"     # the URL has ?v=<time of upload>
    return resp


@bp.put("/api/account/picture")
@api_login_required
def api_set_picture():
    from .photo import process_avatar
    data = request.get_json(silent=True) or {}
    try:
        jpeg = process_avatar(data.get("picture"))
    except ValidationError as exc:
        return api_error(str(exc), 400, "picture")
    repo.set_avatar(db(), current_user()["id"], jpeg)
    return jsonify(ok=True)


@bp.delete("/api/account/picture")
@api_login_required
def api_remove_picture():
    repo.set_avatar(db(), current_user()["id"], None)
    return jsonify(ok=True)


@bp.delete("/api/account")
@api_login_required(verified=False)
def delete_account():
    user = current_user()
    data = request.get_json(silent=True) or {}
    if user["has_password"]:
        if not password_ok(user, data.get("password")):
            return api_error("The password is incorrect.", 400, "password")
    elif not isinstance(data.get("confirm_email"), str) or data["confirm_email"].strip().lower() != user["email"]:
        return api_error("Type your email address to confirm.", 400, "confirm_email")
    from . import billing
    try:
        billing.cancel_before_delete(user["id"])
    except billing.BillingError as exc:
        return api_error(str(exc), 409)
    repo.delete_user(db(), user["id"])
    session.clear()
    current_app.logger.info("deleted user %s", user["id"])
    return jsonify(redirect="/")
