"""Accounts: registration, login, sessions and account settings.

Sessions are Flask's signed cookies (HttpOnly, SameSite=Lax, Secure over
HTTPS) holding the user id and the account's session epoch. Changing the
password bumps the epoch, which logs out every other device.
Passwords are hashed with scrypt (werkzeug.security).
"""

import functools
from typing import Any, Dict, Optional
from urllib.parse import quote

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import repo
from .plans import plan_info
from .validation import EMAIL_RE, ValidationError

bp = Blueprint("auth", __name__)

PASSWORD_MIN, PASSWORD_MAX = 8, 128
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
    if "user" not in g:
        g.user = None
        uid = session.get("uid")
        if isinstance(uid, int):
            user = repo.get_user(db(), uid)
            if user and user["session_epoch"] == session.get("epoch") and not user["disabled_at"]:
                user["plan_info"] = plan_info(user["plan"])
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


def safe_next(target: Optional[str]) -> str:
    """Only allow local redirect targets."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/dashboard"


def login_required(view):
    """For pages: redirect anonymous visitors to the login page."""
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect("/login?next=" + quote(request.full_path.rstrip("?"), safe="/"))
        return view(*args, **kwargs)
    return wrapper


def api_login_required(view):
    """For the JSON API: answer 401 to anonymous requests."""
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user():
            return api_error("Please log in again.", 401)
        return view(*args, **kwargs)
    return wrapper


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
    if not user:
        check_password_hash(_DUMMY_HASH, password)
        return False
    return check_password_hash(user["password_hash"], password)


# ------------------------------------------------------------------- pages

@bp.get("/login")
def login_page():
    if current_user():
        return redirect(safe_next(request.args.get("next")))
    return render_template("auth/login.html", next=safe_next(request.args.get("next")))


@bp.get("/register")
def register_page():
    if current_user():
        return redirect("/dashboard")
    return render_template("auth/register.html")


@bp.get("/account")
@login_required
def account_page():
    user = current_user()
    return render_template("app/account.html", user=user,
                           profile_count=repo.count_profiles(db(), user["id"]),
                           upgrade_url=current_app.config["UPGRADE_URL"])


# --------------------------------------------------------------------- API

@bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    limiter = current_app.extensions["softcard.limits"]["register"]
    if not limiter.allow(request.remote_addr or "unknown"):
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
    user = repo.create_user(db(), email, generate_password_hash(password))
    if not user:
        return api_error("An account with this email already exists. Log in instead.", 409, "email")
    login_session(user)
    current_app.logger.info("registered user %s", user["id"])
    return jsonify(redirect="/dashboard"), 201


@bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    limiter = current_app.extensions["softcard.limits"]["login"]
    if not limiter.allow(request.remote_addr or "unknown"):
        return api_error("Too many login attempts. Please wait a few minutes and try again.", 429)
    email = data.get("email").strip().lower() if isinstance(data.get("email"), str) else ""
    user = repo.get_user_by_email(db(), email) if email else None
    if not password_ok(user, data.get("password")):
        return api_error("The email or password is incorrect.", 401, "password")
    if user["disabled_at"]:
        return api_error("This account has been suspended for breaking the Terms of Use. To appeal, email %s "
                         "from this address." % current_app.config["SUPPORT_EMAIL"], 403)
    repo.record_login(db(), user["id"])
    login_session(user)
    return jsonify(redirect=safe_next(data.get("next")))


@bp.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(redirect="/")


@bp.post("/api/account/password")
@api_login_required
def change_password():
    user = current_user()
    data = request.get_json(silent=True) or {}
    if not password_ok(user, data.get("current_password")):
        return api_error("Your current password is incorrect.", 400, "current_password")
    try:
        password = check_new_password(data.get("new_password"), user["email"], "new_password")
    except ValidationError as exc:
        return api_error(exc.message, 400, exc.field)
    updated = repo.set_password(db(), user["id"], generate_password_hash(password))
    login_session(updated)          # keep this device logged in, every other one is logged out
    return jsonify(ok=True)


@bp.delete("/api/account")
@api_login_required
def delete_account():
    user = current_user()
    data = request.get_json(silent=True) or {}
    if not password_ok(user, data.get("password")):
        return api_error("The password is incorrect.", 400, "password")
    repo.delete_user(db(), user["id"])
    session.clear()
    current_app.logger.info("deleted user %s", user["id"])
    return jsonify(redirect="/")
