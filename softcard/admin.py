"""Admin panel: users, plans, suspensions and admin accounts.

A separate Flask app served only on the admin host (for example
admin.example.com; see ADMIN_HOST). HostDispatcher sends requests for that
host here and everything else to the main site, so the site itself has no
admin routes and no link to the panel.

Security:
  * its own session cookie (qrc_admin, SameSite=Strict, host-only, 12 hours),
    signed with a key derived from SECRET_KEY, so a site session can never be
    used as an admin session;
  * classic HTML forms with a per-session CSRF token and an Origin check;
  * roles, checked on the server for every action (ROLES below); the admin
    created by deploy.sh or create-admin.sh is a manager, and the last
    manager can never be demoted or removed;
  * login rate limit per IP; changing a password logs out every other session;
  * "Forgot password" emails a single-use link (30 minutes); changing the
    email needs the current password and a link sent to the new address, and
    the old address is told. Both end every session. No Google sign-in here;
  * admin credentials are never configured in files or environment variables:
    the first admin is created interactively (infra/deploy.sh asks for it, or
    "python -m softcard.manage create-admin"), the others in the panel.
"""

import datetime as dt
import functools
import hashlib
import hmac
import json
import logging
import math
import secrets
import time
from urllib.parse import quote
from typing import Any, Dict, Optional
from urllib.parse import urlsplit

from flask import (Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for)
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

from . import (admin_articles, admin_mailings, ads, caching, paddle, pricing, reconcile, repo, sponsors as sponsorship,
               twofactor, usage)
from .auth import check_new_password, clean_email, password_ok
from .mailer import send_email
from .db import Database
from .photo import logo_from_bytes
from .plans import PLANS, plan_info
from .ratelimit import RateLimiter
from .validation import ValidationError, check_text, normalize_text, validate_email, validate_url
from .webassets import ASSETS_DIR, asset_url_builder

log = logging.getLogger(__name__)

CSP_ADMIN = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'none'; "
             "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
# The article editor asks for previews and uploads pictures without loading the page again.
CSP_EDITOR = CSP_ADMIN.replace("connect-src 'none'", "connect-src 'self'")
PAGE_SIZE = 50
RESET_TTL = 30 * 60           # admin password links are valid for 30 minutes
EMAIL_CHANGE_TTL = 60 * 60    # links confirming a new admin email, 1 hour
RESEND_AFTER = 60
BLOCK_REASON_MAX = 500
ADMIN_PASSWORD_MIN = 10
SPONSOR_LOGO_UPLOAD_MAX = 5 * 1024 * 1024    # bytes of the logo file an admin uploads (shrunk on the server)
SPONSOR_UNITS = ("day", "week", "month", "year")

# Each role can do everything the roles below it can.
ROLES = {
    "viewer": {"level": 1, "name": "Viewer", "about": "Sees users, profiles and statistics. Cannot change anything."},
    "editor": {"level": 2, "name": "Editor", "about": "Also changes plans, suspends, reactivates and deletes users, manages sponsors and writes articles."},
    "manager": {"level": 3, "name": "Manager", "about": "Also sets the prices and the ads, sends emails to all users, adds admins, changes their roles and removes them."},
}
ROLE_ORDER = ("manager", "editor", "viewer")


def host_only(value: str) -> str:
    """'Admin.Example.com:443' -> 'admin.example.com'."""
    value = (value or "").strip().lower()
    if "://" in value:
        value = urlsplit(value).netloc
    if value.startswith("["):                       # IPv6 literal
        return value.split("]")[0] + "]"
    return value.split(":")[0].rstrip(".")


class HostDispatcher:
    """WSGI middleware: requests for the admin host go to the admin app."""

    def __init__(self, site, admin_app, admin_host: str):
        self.site = site
        self.admin_app = admin_app
        self.admin_host = host_only(admin_host)

    def __call__(self, environ, start_response):
        host = environ.get("HTTP_HOST") or environ.get("SERVER_NAME", "")
        if self.admin_host and host_only(host) == self.admin_host:
            return self.admin_app(environ, start_response)
        return self.site(environ, start_response)


def check_admin_password(value: Any, email: str) -> str:
    """Admin passwords: the account rules, plus a longer minimum."""
    password = check_new_password(value, email)
    if len(password) < ADMIN_PASSWORD_MIN:
        raise ValidationError("Admin passwords need at least %d characters." % ADMIN_PASSWORD_MIN, "password")
    return password


def create_admin_app(site_config, db: Database) -> Flask:
    app = Flask(__name__, static_folder=ASSETS_DIR, static_url_path="/assets", template_folder="templates")
    app.session_interface = caching.SessionInterface()
    https = site_config["PUBLIC_BASE_URL"].startswith("https://")
    app.config.update(
        # A distinct key: site session cookies are not valid here and vice versa.
        # (The label predates the rename to Softcard; changing it would log every admin out.)
        SECRET_KEY=hmac.new(site_config["SECRET_KEY"].encode(), b"qrcontact-admin-session", hashlib.sha256).hexdigest(),
        PUBLIC_BASE_URL=site_config["PUBLIC_BASE_URL"],
        SUPPORT_EMAIL=site_config.get("SUPPORT_EMAIL", ""),
        PADDLE_ENV=site_config.get("PADDLE_ENV", "sandbox"),
        PADDLE_API_KEY=site_config.get("PADDLE_API_KEY", ""),
        **{key: site_config.get(key, "") for key in pricing.CONFIG_KEYS},
        APP_VERSION=site_config["APP_VERSION"],
        MAX_CONTENT_LENGTH=64 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=3600,
        SESSION_COOKIE_NAME="qrc_admin",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=https,
        PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12),
    )
    app.extensions["softcard.db"] = db              # for pricing.py and sponsors.py
    login_limiter = RateLimiter(site_config.get("ADMIN_LOGIN_RATE_PER_15MIN", 10), 900)
    email_limiter = RateLimiter(10, 3600)          # emailed links per IP and per admin
    code_limiter = RateLimiter(30, 900)            # two-step sign-in codes per IP
    code_account_limiter = RateLimiter(twofactor.WRONG_PER_ACCOUNT, 900)     # and per admin
    if not repo.count_admins(db):
        log.warning("no admin account exists yet: run infra/deploy.sh, or "
                    "python -m softcard.manage create-admin, to create the first one")

    # ----------------------------------------------------------- sessions

    def current_admin() -> Optional[Dict[str, Any]]:
        if "admin" not in g:
            g.admin = None
            admin_id = session.get("aid")
            if isinstance(admin_id, int):
                admin = repo.get_admin(db, admin_id)
                if admin and admin["session_epoch"] == session.get("epoch"):
                    g.admin = admin
                else:
                    session.clear()
        return g.admin

    def start_session(admin: Dict[str, Any]) -> None:
        session.clear()
        session.permanent = True
        session["aid"] = admin["id"]
        session["epoch"] = admin["session_epoch"]
        session["csrf"] = secrets.token_urlsafe(24)
        g.pop("admin", None)

    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return session["csrf"]

    def can(role: str) -> bool:
        """Does the logged-in admin have at least this role?"""
        admin = current_admin()
        return bool(admin) and ROLES[admin["role"]]["level"] >= ROLES[role]["level"]

    def login_required(view, role: str = "viewer"):
        @functools.wraps(view)
        def wrapper(*args, **kwargs):
            if not current_admin():
                target = request.full_path.rstrip("?") if request.method == "GET" else "/"
                return redirect(url_for("login", next=target))
            if not can(role):
                abort(403)
            return view(*args, **kwargs)
        return wrapper

    def editor_required(view):
        return login_required(view, "editor")

    def manager_required(view):
        return login_required(view, "manager")

    def safe_next(target: Optional[str]) -> str:
        if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
            return target
        return "/"

    def site_url() -> str:
        """The main site's base URL, for links to public profiles."""
        if app.config["PUBLIC_BASE_URL"]:
            return app.config["PUBLIC_BASE_URL"].rstrip("/")
        host = request.host
        if host.lower().startswith("admin."):
            host = host[len("admin."):]
        return "%s://%s" % (request.scheme, host)

    # ----------------------------------------------------- request hardening

    @app.before_request
    def csrf_guard():
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return None
        origin = request.headers.get("Origin")
        if origin and origin.rstrip("/") != request.host_url.rstrip("/"):
            abort(403)
        if request.endpoint == "sponsor_add":          # carries a logo file
            request.max_content_length = SPONSOR_LOGO_UPLOAD_MAX + 64 * 1024
        elif request.endpoint in admin_articles.UPLOAD_LIMITS and can("editor"):
            request.max_content_length = admin_articles.UPLOAD_LIMITS[request.endpoint]
        elif request.endpoint in admin_mailings.UPLOAD_LIMITS and can("manager"):
            request.max_content_length = admin_mailings.UPLOAD_LIMITS[request.endpoint]
        sent = request.form.get("csrf", "")
        if not sent or not session.get("csrf") or not hmac.compare_digest(sent, session["csrf"]):
            if request.endpoint in ("login", "two_factor_login"):
                flash("Your session expired. Please try again.", "error")
                return redirect(url_for("login"))
            abort(403)
        return None

    @app.after_request
    def headers(resp: Response) -> Response:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        if resp.mimetype == "text/html" and "Content-Security-Policy" not in resp.headers:
            editor = request.endpoint in ("article_edit", "article_save", *admin_mailings.EDITORS)
            resp.headers["Content-Security-Policy"] = CSP_EDITOR if editor else CSP_ADMIN
        if not request.path.startswith(("/assets/", "/articles/media/")):
            resp.headers["Cache-Control"] = caching.PRIVATE
        return caching.cache_headers(resp)

    # ------------------------------------------------------------ templates

    asset = asset_url_builder(app.config["APP_VERSION"])

    @app.context_processor
    def template_globals():
        return {"asset": asset, "admin": current_admin(), "csrf_token": csrf_token, "can": can,
                "roles": ROLES, "role_order": ROLE_ORDER,
                "plan_info": plan_info, "year": dt.date.today().year}

    @app.template_filter("date")
    def format_date(value) -> str:
        return "%d %s" % (value.day, value.strftime("%b %Y")) if value else "—"

    @app.template_filter("datetime")
    def format_datetime(value) -> str:
        if not value:
            return "—"
        return "%d %s" % (value.day, value.astimezone(dt.timezone.utc).strftime("%b %Y, %H:%M UTC"))

    @app.template_filter("ago")
    def ago(value) -> str:
        if not value:
            return "never"
        seconds = (dt.datetime.now(dt.timezone.utc) - value).total_seconds()
        for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
            if seconds >= size:
                n = int(seconds // size)
                return "%d %s%s ago" % (n, unit, "" if n == 1 else "s")
        return "just now"

    @app.template_filter("num")
    def num(value) -> str:
        return "{:,}".format(value or 0)

    @app.template_filter("money")
    def money(amount, currency) -> str:
        """An amount in the lowest unit (cents), as Paddle sends it: 1050, "USD" -> "$10.50"."""
        return paddle.price_label(int(amount or 0), currency or "USD")

    # ------------------------------------------------------------- sign in

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            if current_admin():
                return redirect(safe_next(request.args.get("next")))
            return render_template("admin/login.html", next=safe_next(request.args.get("next")),
                                   no_admins=repo.count_admins(db) == 0)
        if not login_limiter.allow(request.remote_addr or "unknown"):
            flash("Too many login attempts. Please wait a few minutes and try again.", "error")
            return redirect(url_for("login"))
        email = request.form.get("email", "").strip().lower()
        admin = repo.get_admin_by_email(db, email) if email else None
        if not password_ok(admin, request.form.get("password")):
            log.warning("failed admin login for %r from %s", email[:254], request.remote_addr)
            flash("The email or password is incorrect.", "error")
            return render_template("admin/login.html", next=safe_next(request.form.get("next")),
                                   email=email, no_admins=False), 401
        if admin["totp_on_at"]:         # the password is right: now the code from the app
            session.clear()
            session["mfa"] = {"aid": admin["id"], "epoch": admin["session_epoch"],
                              "next": safe_next(request.form.get("next")), "at": int(time.time())}
            session["csrf"] = secrets.token_urlsafe(24)
            return redirect(url_for("two_factor_login"))
        repo.record_admin_login(db, admin["id"])
        start_session(admin)
        log.info("admin %s logged in from %s", admin["id"], request.remote_addr)
        return redirect(safe_next(request.form.get("next")))

    def pending_admin() -> Optional[Dict[str, Any]]:
        pending = session.get("mfa")
        if not isinstance(pending, dict) or not isinstance(pending.get("aid"), int) \
                or time.time() - (pending.get("at") or 0) > twofactor.PENDING_TTL:
            return None
        admin = repo.get_admin(db, pending["aid"])
        if not admin or admin["session_epoch"] != pending.get("epoch") or not admin["totp_on_at"]:
            return None
        return admin

    @app.route("/login/two-factor", methods=["GET", "POST"])
    def two_factor_login():
        if current_admin():
            return redirect("/")
        admin = pending_admin()
        if not admin:
            flash("Logging in took too long. Please log in again.", "error")
            return redirect(url_for("login"))
        if request.method == "GET":
            return render_template("admin/two_factor_login.html")
        ip, key = request.remote_addr or "unknown", "admin:%d" % admin["id"]
        if code_limiter.full(ip) or code_account_limiter.full(key):
            flash("Too many wrong codes. Please wait 15 minutes and try again.", "error")
            return render_template("admin/two_factor_login.html"), 429
        kind = twofactor.use(db, "admins", admin["id"], twofactor.clean_code(request.form.get("code")),
                             app.config["SECRET_KEY"])
        if not kind:
            code_limiter.allow(ip)
            code_account_limiter.allow(key)
            log.warning("wrong two-step sign-in code for admin %s from %s", admin["id"], request.remote_addr)
            flash("That code isn't right, or it was already used. Try the newest code in your app.", "error")
            return render_template("admin/two_factor_login.html"), 401
        next_url = session["mfa"].get("next")
        repo.record_admin_login(db, admin["id"])
        start_session(admin)
        log.info("admin %s logged in from %s%s", admin["id"], request.remote_addr,
                 " with a recovery code" if kind == "recovery" else "")
        if kind == "recovery":
            send_email(admin["email"], "admin_two_factor", change="recovery", when=now_text(), admin_url=admin_url(),
                       left=repo.two_factor_recovery_left(db, "admins", admin["id"]))
        return redirect(safe_next(next_url))

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ------------------------------------------------------ emailed links

    def token_hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def now_text() -> str:
        return dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y, %H:%M")

    def admin_url() -> str:
        return request.url_root.rstrip("/")

    def email_link(admin: Dict[str, Any], purpose: str, path: str, ttl: int, kind: str, to: str,
                   new_email: Optional[str] = None, **values: Any) -> bool:
        """Create a link token, email it, and drop it again if sending fails."""
        token = secrets.token_urlsafe(32)
        repo.create_admin_token(db, admin["id"], purpose, token_hash(token), ttl, new_email)
        sent = send_email(to, kind, url="%s%s?token=%s" % (admin_url(), path, quote(token)),
                          minutes=ttl // 60, admin_url=admin_url(), **values)
        if not sent:
            repo.delete_admin_tokens(db, admin["id"], purpose)
        return sent

    def may_send(admin_id: int, purpose: str) -> bool:
        age = repo.admin_token_age(db, admin_id, purpose)
        return (age is None or age >= RESEND_AFTER) and email_limiter.allow("admin:%d" % admin_id)

    def link_target(purpose: str) -> Optional[Dict[str, Any]]:
        token = request.values.get("token", "")
        return repo.admin_for_token(db, token_hash(token), purpose) if 20 <= len(token) <= 100 else None

    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        """Same answer whether or not the email belongs to an admin."""
        if request.method == "GET":
            return render_template("admin/forgot.html", email=request.args.get("email", "")[:254], sent=False)
        email = request.form.get("email", "").strip().lower()[:254]
        if not email_limiter.allow(request.remote_addr or "unknown"):
            flash("Too many requests. Please wait a while and try again.", "error")
            return render_template("admin/forgot.html", email=email, sent=False), 429
        admin = repo.get_admin_by_email(db, email) if email else None
        if admin and may_send(admin["id"], "reset"):
            email_link(admin, "reset", "/reset-password", RESET_TTL, "admin_password_reset", admin["email"])
            log.info("admin password link sent to admin %s", admin["id"])
        elif not admin:
            log.info("admin password link requested for an unknown email from %s", request.remote_addr)
        return render_template("admin/forgot.html", email=email, sent=True)

    @app.route("/reset-password", methods=["GET", "POST"])
    def reset_password():
        target = link_target("reset")
        token = request.values.get("token", "")
        if not target:
            return render_template("admin/reset.html", target=None), (400 if request.method == "POST" else 200)
        if request.method == "POST":
            if request.form.get("new_password") != request.form.get("repeat_password"):
                flash("The new passwords do not match.", "error")
            else:
                try:
                    password = check_admin_password(request.form.get("new_password"), target["email"])
                except ValidationError as exc:
                    flash(exc.message, "error")
                else:
                    repo.reset_admin_password(db, target["id"], generate_password_hash(password))
                    send_email(target["email"], "admin_password_changed", when=now_text(), by_link=True,
                               admin_url=admin_url())
                    log.info("admin %s reset their password with an emailed link", target["id"])
                    session.clear()
                    flash("Your password was changed. Log in with the new password.", "ok")
                    return redirect(url_for("login"))
        return render_template("admin/reset.html", target=target, token=token)

    @app.route("/confirm-email", methods=["GET", "POST"])
    def confirm_email():
        """GET shows a button, POST changes the email (link scanners only GET)."""
        target = link_target("email")
        if not target:
            return render_template("admin/confirm_email.html", target=None), (400 if request.method == "POST" else 200)
        if request.method == "POST":
            old_email = target["email"]
            changed = repo.change_admin_email(db, target["id"], target["new_email"])
            if not changed:
                flash("Another admin already uses %s." % target["new_email"], "error")
                return redirect(url_for("login"))
            send_email(old_email, "admin_email_changed", new_email=changed["email"], when=now_text(),
                       admin_url=admin_url())
            log.info("admin %s changed their email", target["id"])
            session.clear()
            flash("Your admin email is now %s. Log in with it." % changed["email"], "ok")
            return redirect(url_for("login"))
        return render_template("admin/confirm_email.html", target=target, token=request.args.get("token", ""))

    # ------------------------------------------------------------ overview

    @app.get("/")
    @login_required
    def overview():
        return render_template("admin/overview.html", stats=repo.stats(db),
                               recent=repo.search_users(db, limit=8), site=site_url())

    # ----------------------------------------------------------- alive profile job searches

    @app.get("/alive-jobs")
    @manager_required
    def alive_jobs_missed():
        """Job searches in the alive profile creator with no match (alive.py), so we know which jobs to add next."""
        rows = db.all("SELECT query, count, last_seen FROM alive_job_misses ORDER BY count DESC, last_seen DESC LIMIT 200")
        return render_template("admin/alive_jobs.html", rows=rows)

    # ----------------------------------------------------------- analytics

    @app.get("/analytics")
    @manager_required
    def analytics():
        """Where sign-ups and income come from (analytics.py): the last months, then one month in detail."""
        from datetime import datetime, timezone
        months = repo.analytics_months(db, 6)
        picked = request.args.get("month", "")
        start = next((m["start"] for m in months if m["start"].strftime("%Y-%m") == picked), months[0]["start"])
        return render_template("admin/analytics.html", months=months, start=start, month=repo.analytics_month(db, start),
                               now=repo.analytics_now(db), today=datetime.now(timezone.utc))

    # --------------------------------------------------------------- users

    @app.get("/users")
    @login_required
    def users():
        q = request.args.get("q", "").strip()[:254]
        plan = request.args.get("plan", "")
        plan = plan if plan in PLANS else ""
        status = request.args.get("status", "")
        status = status if status in ("active", "suspended") else ""
        total = repo.count_users(db, q, plan, status)
        pages = max(1, math.ceil(total / PAGE_SIZE))
        page = min(max(request.args.get("page", 1, type=int) or 1, 1), pages)
        rows = repo.search_users(db, q, plan, status, PAGE_SIZE, (page - 1) * PAGE_SIZE)
        return render_template("admin/users.html", rows=rows, total=total, page=page, pages=pages,
                               q=q, plan=plan, status=status, page_size=PAGE_SIZE)

    def load_user(user_id: int) -> Dict[str, Any]:
        user = repo.user_summary(db, user_id)
        if not user:
            abort(404)
        return user

    @app.get("/users/<int:user_id>")
    @login_required
    def user_detail(user_id: int):
        user = load_user(user_id)
        plan = plan_info(user["plan"], repo.current_subscription(db, user_id))
        return render_template("admin/user.html", user=user, plan=plan,
                               subscription=repo.latest_subscription(db, user_id),
                               credits=usage.credits({"id": user_id, "plan_info": plan}), max_grant=usage.MAX_GRANT,
                               credit_history=repo.credit_history(db, user_id),
                               profiles=repo.list_profiles(db, user_id), site=site_url())

    @app.post("/users/<int:user_id>/credits")
    @editor_required
    def user_credits(user_id: int):
        user = load_user(user_id)
        raw = request.form.get("credits", "").strip()
        note = normalize_text(request.form.get("note", ""))[:200]
        if not raw.isdecimal() or not 1 <= int(raw) <= usage.MAX_GRANT:
            flash("Credits: a whole number from 1 to %d." % usage.MAX_GRANT, "error")
        else:
            repo.add_credits(db, user_id, int(raw), "grant", note, current_admin()["id"])
            log.info("admin %s gave user %s %s credits", current_admin()["id"], user_id, raw)
            flash("%s now has %s more credit%s." % (user["email"], raw, "" if raw == "1" else "s"), "ok")
        return redirect(url_for("user_detail", user_id=user_id) + "#credits")

    @app.post("/users/<int:user_id>/plan")
    @editor_required
    def user_plan(user_id: int):
        user = load_user(user_id)
        plan = request.form.get("plan", "")
        if plan not in PLANS:
            abort(400)
        if plan != user["plan"]:
            repo.set_plan(db, user_id, plan)
            log.info("admin %s set user %s to %s", current_admin()["id"], user_id, plan)
            if plan == "premium":
                flash("%s now has complimentary Premium. All their profiles have the premium features."
                      % user["email"], "ok")
            elif repo.current_subscription(db, user_id):
                flash("Complimentary Premium removed. %s stays Premium through their paid subscription."
                      % user["email"], "ok")
            else:
                flash("%s is now on Basic. Their premium content is kept but hidden until they are Premium again."
                      % user["email"], "ok")
        return redirect(url_for("user_detail", user_id=user_id))

    @app.post("/users/<int:user_id>/status")
    @editor_required
    def user_status(user_id: int):
        user = load_user(user_id)
        suspend = request.form.get("action") == "suspend"
        repo.set_disabled(db, user_id, suspend)
        log.info("admin %s %s user %s", current_admin()["id"], "suspended" if suspend else "reactivated", user_id)
        flash(("%s is suspended: they are logged out and their profiles are offline." if suspend else
               "%s is active again.") % user["email"], "ok")
        return redirect(url_for("user_detail", user_id=user_id))

    @app.post("/users/<int:user_id>/two-factor")
    @editor_required
    def user_two_factor_reset(user_id: int):
        """For a user who lost their phone and their recovery codes, after checking it's really them."""
        user = load_user(user_id)
        if repo.two_factor_disable(db, "users", user_id) is not None:
            log.info("admin %s switched off two-step sign-in for user %s", current_admin()["id"], user_id)
            send_email(user["email"], "two_factor", change="reset", when=now_text(), google=user["has_google"])
            flash("Two-step sign-in is off for %s. They can log in again and switch it on again on their account page."
                  % user["email"], "ok")
        return redirect(url_for("user_detail", user_id=user_id))

    @app.post("/users/<int:user_id>/delete")
    @editor_required
    def user_delete(user_id: int):
        user = load_user(user_id)
        if request.form.get("confirm_email", "").strip().lower() != user["email"]:
            flash("Type the account's email address to confirm the deletion.", "error")
            return redirect(url_for("user_detail", user_id=user_id))
        block = request.form.get("block") == "1"
        reason = request.form.get("reason", "").strip()[:BLOCK_REASON_MAX]
        sub = repo.current_subscription(db, user_id)
        if sub:     # stop the billing first: nobody should pay for a deleted account
            try:
                paddle.cancel_now(app.config["PADDLE_ENV"], app.config["PADDLE_API_KEY"], sub["paddle_subscription_id"])
            except paddle.PaddleError as exc:
                log.error("could not cancel subscription %s of user %s: %s", sub["paddle_subscription_id"], user_id, exc)
                flash("This user has an active subscription (%s) that could not be cancelled automatically. Cancel it "
                      "in the Paddle dashboard, then delete the account." % sub["paddle_subscription_id"], "error")
                return redirect(url_for("user_detail", user_id=user_id))
            log.info("admin %s cancelled subscription %s of user %s", current_admin()["id"],
                     sub["paddle_subscription_id"], user_id)
        repo.delete_user(db, user_id, reason if block else None, current_admin()["id"])
        log.info("admin %s deleted user %s%s", current_admin()["id"], user_id, " and blocked the email" if block else "")
        flash("Deleted %s and their %d profile%s.%s" % (
            user["email"], user["profiles"], "" if user["profiles"] == 1 else "s",
            " The email is blocked from registering again." if block else ""), "ok")
        return redirect(url_for("users"))

    # ------------------------------------------------------- block list

    @app.get("/blocked")
    @login_required
    def blocked():
        q = request.args.get("q", "").strip()[:254]
        return render_template("admin/blocked.html", rows=repo.list_blocked_emails(db, q), q=q,
                               form={}, reason_max=BLOCK_REASON_MAX)

    @app.post("/blocked")
    @editor_required
    def blocked_add():
        form = {"email": request.form.get("email", ""), "reason": request.form.get("reason", "").strip()}
        try:
            email = clean_email(form["email"])
        except ValidationError as exc:
            return render_template("admin/blocked.html", rows=repo.list_blocked_emails(db), q="", form=form,
                                   error=exc.message, reason_max=BLOCK_REASON_MAX), 400
        if repo.get_user_by_email(db, email):
            return render_template("admin/blocked.html", rows=repo.list_blocked_emails(db), q="", form=form,
                                   error="An account with this email exists. Open it under Users and delete it "
                                         "with “Block this email” ticked.", reason_max=BLOCK_REASON_MAX), 400
        repo.block_email(db, email, form["reason"][:BLOCK_REASON_MAX], current_admin()["id"])
        log.info("admin %s blocked an email", current_admin()["id"])
        flash("%s can no longer be used to register." % email, "ok")
        return redirect(url_for("blocked"))

    # ---------------------------------------------------------------- jobs

    @app.get("/jobs")
    @login_required
    def admin_jobs():
        from . import jobs as job_texts

        def show(rows):
            for r in rows:
                r["path"] = "%s/jobs/%s-%d" % (site_url(), job_texts.words(r), r["number"])
                r["location"] = job_texts.location_text(r)
                r["salary"] = job_texts.salary_text(r)
            return rows
        return render_template("admin/jobs.html", to_check=show(repo.admin_jobs_to_check(db)),
                               reported=show(repo.admin_reported_jobs(db)), hide_after=repo.JOB_HIDE_REPORTS,
                               reasons=job_texts.REPORT_REASONS)

    @app.post("/jobs/<int:number>/<action>")
    @editor_required
    def admin_job_action(number: int, action: str):
        if action not in ("approve", "hide", "block"):
            abort(404)
        if action == "block":
            row = db.one("SELECT user_id FROM job_posts WHERE number = %s", (number,))
            if not row:
                abort(404)
            repo.set_disabled(db, row["user_id"], True)
            repo.admin_job_action(db, number, "hide")
            log.info("admin %s suspended user %s because of job %s", current_admin()["id"], row["user_id"], number)
            flash("The account is suspended: its jobs, profiles and pages are offline. Undo it on the user's page.", "ok")
            return redirect(url_for("admin_jobs"))
        if not repo.admin_job_action(db, number, action):
            abort(404)
        log.info("admin %s %s job %s", current_admin()["id"], "approved" if action == "approve" else "hid", number)
        flash("Job %d %s." % (number, "is shown in Find jobs" if action == "approve" else "is hidden from Find jobs"), "ok")
        return redirect(url_for("admin_jobs"))

    @app.post("/blocked/remove")
    @editor_required
    def blocked_remove():
        email = request.form.get("email", "").strip().lower()
        if repo.unblock_email(db, email):
            log.info("admin %s unblocked an email", current_admin()["id"])
            flash("%s is unblocked and can register again." % email, "ok")
        return redirect(url_for("blocked"))

    # ------------------------------------------------------------ sponsors

    LOGO_TOO_LARGE = "The logo file is larger than %d MB. Export a smaller version and try again." % (
        SPONSOR_LOGO_UPLOAD_MAX // (1024 * 1024))

    def sponsors_page(form: Optional[Dict[str, Any]] = None, error: str = "", field: str = ""):
        limit = sponsorship.max_sponsors()
        spots = repo.sponsor_slots(db)
        if form is None:
            d = sponsorship.duration() or {"n": 5, "unit": "month"}
            form = {"duration_n": str(d["n"]), "duration_unit": d["unit"]}
        return render_template("admin/sponsors.html", rows=repo.list_sponsors(db), site=site_url(), limit=limit,
                               live=spots["live"], next_end=spots["next_end"], full=bool(limit) and spots["live"] >= limit,
                               form=form, error=error, field=field, units=SPONSOR_UNITS,
                               logo_max=SPONSOR_LOGO_UPLOAD_MAX, logo_max_mb=SPONSOR_LOGO_UPLOAD_MAX // (1024 * 1024))

    @app.get("/sponsors")
    @login_required
    def sponsors():
        return sponsors_page()

    @app.post("/sponsors")
    @editor_required
    def sponsor_add():
        form = {k: request.form.get(k, "") for k in ("name", "website", "email", "duration_n", "duration_unit")}
        try:
            name = check_text("name", "Company or name", normalize_text(form["name"]), sponsorship.NAME_LIMIT, True)
            website = validate_url("website", "Website", normalize_text(form["website"]))
            email = validate_email("email", "Email", normalize_text(form["email"]))
            unit = form["duration_unit"] if form["duration_unit"] in SPONSOR_UNITS else ""
            period = pricing.parse_duration("%s %s" % (form["duration_n"].strip(), unit))
            if not period:
                raise ValidationError("Enter how long the logo stays on the home page, for example 5 months.", "duration")
            upload = request.files.get("logo")
            if not upload or not upload.filename:
                raise ValidationError("Choose the sponsor's logo.", "logo")
            raw = upload.read(SPONSOR_LOGO_UPLOAD_MAX + 1)
            if len(raw) > SPONSOR_LOGO_UPLOAD_MAX:
                raise ValidationError(LOGO_TOO_LARGE, "logo")
            logo = logo_from_bytes(raw, "logo", 480, 220_000)
        except ValidationError as exc:
            return sponsors_page(form, exc.message, exc.field or ""), 400
        row = repo.add_sponsor(db, name, website, email, logo, period["interval"], current_admin()["id"],
                               sponsorship.max_sponsors())
        if not row:
            return sponsors_page(form, "Every sponsor spot is in use. You can add a sponsor when a sponsorship ends, "
                                       "or hide or delete one first."), 409
        log.info("admin %s added sponsor %s for %s", current_admin()["id"], row["id"], period["label"])
        flash("%s is on the home page until %s." % (name, format_date(row["ends_at"])), "ok")
        return redirect(url_for("sponsors"))

    @app.get("/sponsors/<int:sponsor_id>/logo.png")
    @login_required
    def sponsor_logo(sponsor_id: int):
        row = repo.sponsor_logo(db, sponsor_id, public=False)
        if not row:
            abort(404)
        resp = Response(bytes(row["logo"]), mimetype="image/png")
        resp.headers["Cache-Control"] = "private, max-age=300"
        return resp

    @app.post("/sponsors/<int:sponsor_id>/visibility")
    @editor_required
    def sponsor_visibility(sponsor_id: int):
        hide = request.form.get("action") == "hide"
        if repo.set_sponsor_hidden(db, sponsor_id, hide):
            log.info("admin %s %s sponsor %s", current_admin()["id"], "hid" if hide else "showed", sponsor_id)
            flash("The sponsor is hidden from the home page." if hide else "The sponsor is shown on the home page again.", "ok")
        return redirect(url_for("sponsors"))

    @app.post("/sponsors/<int:sponsor_id>/delete")
    @editor_required
    def sponsor_delete(sponsor_id: int):
        if repo.delete_sponsor(db, sponsor_id):
            log.info("admin %s deleted sponsor %s", current_admin()["id"], sponsor_id)
            flash("Sponsor deleted.", "ok")
        return redirect(url_for("sponsors"))

    admin_articles.register(app, db, login_required, editor_required, current_admin, site_url)
    admin_mailings.register(app, db, manager_required, current_admin, site_url)

    # -------------------------------------------------------------- prices

    PRICE_FIELDS = pricing.KINDS + ("duration_n", "duration_unit", "sponsor_max") + tuple(p + "_credits" for p in pricing.PACKS)

    def prices_page(form: Optional[Dict[str, str]] = None, error: str = "", field: str = "",
                    review: Optional[Dict[str, Any]] = None, warnings=()):
        row, now = pricing.current_row(), pricing.settings()
        if form is None:
            d = pricing.parse_duration(now["sponsor_duration"]) or {"n": 5, "unit": "month"}
            form = dict({kind: now[kind]["id"] for kind in pricing.KINDS}, duration_n=str(d["n"]),
                        duration_unit=d["unit"], sponsor_max=str(now["sponsor_max"]),
                        **{p + "_credits": str(now[p].get("credits") or "") for p in pricing.PACKS})
        return render_template("admin/prices.html", form=form, error=error, field=field, now=now, review=review,
                               warnings=warnings, names=pricing.NAMES, kinds=pricing.KINDS, packs=pricing.PACKS,
                               max_pack_credits=pricing.MAX_PACK_CREDITS,
                               intervals=pricing.INTERVALS, job=repo.job(db, reconcile.JOB), units=SPONSOR_UNITS,
                               base=row["id"] if row else 0, live=pricing.environment() == "production",
                               has_key=bool(app.config["PADDLE_API_KEY"]), seen=json.dumps(review, sort_keys=True),
                               history=[dict(h, data=pricing.complete(h["data"]))
                                        for h in repo.billing_settings_history(db, pricing.environment())])

    @app.route("/prices", methods=["GET", "POST"])
    @manager_required
    def prices():
        """Two steps: "check" reads the prices from Paddle and shows them next
        to the current ones; "save" reads them again and puts them in use."""
        if request.method == "GET":
            return prices_page()
        env = pricing.environment()
        form = {key: request.form.get(key, "").strip()[:100] for key in PRICE_FIELDS}
        try:
            new, warnings = pricing.check(
                form, pricing.settings(), lambda price: paddle.get_price(env, app.config["PADDLE_API_KEY"], price), env)
        except ValidationError as exc:
            return prices_page(form, exc.message, exc.field or ""), 400
        row = pricing.current_row()
        if row and new == row["data"]:
            flash("Checked with Paddle: the website already shows these prices. Nothing was changed.", "ok")
            return redirect(url_for("prices"))
        if request.form.get("step") != "save":
            return prices_page(form, review=new, warnings=warnings)
        if request.form.get("seen") != json.dumps(new, sort_keys=True):
            return prices_page(form, "A price was changed in Paddle just now. Check the new values below before you save.",
                               review=new, warnings=warnings), 409
        base = request.form.get("base", "")
        if not repo.save_billing_settings(db, env, new, current_admin()["id"], int(base) if base.isdecimal() else -1,
                                          pricing.from_env(app.config)):
            flash("Another admin changed the prices while you were here. These are the current ones: make your "
                  "change again.", "error")
            return redirect(url_for("prices"))
        log.info("admin %s changed the %s prices: %s", current_admin()["id"], env, json.dumps(new, sort_keys=True))
        flash("Saved. The website now uses these prices.", "ok")
        return redirect(url_for("prices"))

    @app.post("/prices/check-payments")
    @manager_required
    def check_payments():
        """The daily check (reconcile.py), now."""
        result = reconcile.run()
        log.info("admin %s checked the payments", current_admin()["id"])
        if result["errors"]:
            flash("The check wasn't complete. " + " ".join(result["errors"]), "error")
        elif result["corrected"]:
            flash("Compared with Paddle: %d corrected." % result["corrected"], "ok")
        else:
            flash("Compared with Paddle: everything is up to date.", "ok")
        return redirect(url_for("prices"))

    # ----------------------------------------------------------------- ads

    @app.route("/ads", methods=["GET", "POST"])
    @manager_required
    def ads_settings():
        row = repo.ad_settings(db)
        now, error, field = (row["data"] if row else ads.NOTHING), "", ""
        form = dict({place: now["units"].get(place, "") for place in ads.PLACES}, publisher=now["publisher"], on=now["on"])
        if request.method == "POST":
            form = {key: request.form.get(key, "")[:ads.INPUT_MAX] for key in ("publisher", "on", *ads.PLACES)}
            try:
                new = ads.validate(form)
            except ValidationError as exc:
                error, field = exc.message, exc.field or ""
            else:
                base = request.form.get("base", "")
                if new == now:
                    flash("Nothing was changed.", "ok")
                elif not repo.save_ad_settings(db, new, current_admin()["id"], int(base) if base.isdecimal() else -1):
                    flash("Another admin changed the ads while you were here. These are the current settings: make your "
                          "change again.", "error")
                else:
                    log.info("admin %s changed the ads: %s", current_admin()["id"], json.dumps(new, sort_keys=True))
                    flash("Saved. The ads are on." if new["on"] else "Saved. The ads are off.", "ok")
                return redirect(url_for("ads_settings"))
        return render_template("admin/ads.html", form=form, error=error, field=field, now=now, base=row["id"] if row else 0,
                               places=ads.PLACES, place_names=ads.names, input_max=ads.INPUT_MAX, site=site_url(),
                               history=repo.ad_settings_history(db)), 400 if error else 200

    # --------------------------------------------------------------- usage

    @app.route("/usage", methods=["GET", "POST"])
    @manager_required
    def usage_settings():
        row = repo.usage_settings(db)
        now, error, field = usage.settings(), "", ""
        form = {"free_credits": str(now["free_credits"]), **{"email_" + k: "1" if on else "" for k, on in now["emails"].items()},
                **{k: str(v) for k, v in now["limits"].items()}}
        if request.method == "POST":
            form = {key: request.form.get(key, "")[:20]
                    for key in ("free_credits", *("email_" + k for k in usage.OPTIONAL_EMAILS), *usage.LIMITS)}
            try:
                new = usage.validate(form)
            except ValidationError as exc:
                error, field = exc.message, exc.field or ""
            else:
                base = request.form.get("base", "")
                if row and new == now:
                    flash("Nothing was changed.", "ok")
                elif not repo.save_usage_settings(db, new, current_admin()["id"], int(base) if base.isdecimal() else -1):
                    flash("Another admin changed these settings while you were here. These are the current settings: make "
                          "your change again.", "error")
                else:
                    log.info("admin %s changed the usage settings: %s", current_admin()["id"], json.dumps(new, sort_keys=True))
                    flash("Saved.", "ok")
                return redirect(url_for("usage_settings"))
        return render_template("admin/usage.html", form=form, error=error, field=field, now=now, base=row["id"] if row else 0,
                               emails=usage.OPTIONAL_EMAILS, costs=usage.COSTS, max_free=usage.MAX_FREE_CREDITS, limits=usage.LIMITS,
                               defaults=usage.DEFAULTS["limits"],
                               history=repo.usage_settings_history(db), email_names=lambda e: ", ".join(
                                   usage.OPTIONAL_EMAILS[k][0] for k, on in e.items() if on and k in usage.OPTIONAL_EMAILS)), \
            400 if error else 200

    # -------------------------------------------------------------- admins

    @app.route("/admins", methods=["GET", "POST"])
    @manager_required
    def admins():
        form = {"role": "viewer"}
        if request.method == "POST":
            form = {"email": request.form.get("email", ""), "role": request.form.get("role", "")}
            try:
                if form["role"] not in ROLES:
                    raise ValidationError("Choose a role for the new admin.", "role")
                email = clean_email(form["email"])
                password = check_admin_password(request.form.get("password"), email)
            except ValidationError as exc:
                flash(exc.message, "error")
            else:
                created = repo.create_admin(db, email, generate_password_hash(password), form["role"],
                                            current_admin()["id"])
                if created:
                    log.info("admin %s added admin %s as %s", current_admin()["id"], created["id"], form["role"])
                    flash("%s can now log in to the admin panel as %s." % (email, ROLES[form["role"]]["name"]), "ok")
                    return redirect(url_for("admins"))
                flash("%s is already an admin." % email, "error")
        return render_template("admin/admins.html", admins=repo.list_admins(db), form=form)

    LAST_MANAGER = "There must always be at least one manager. Make another admin a manager first."

    @app.post("/admins/<int:admin_id>/role")
    @manager_required
    def admin_role(admin_id: int):
        role = request.form.get("role", "")
        if role not in ROLES:
            abort(400)
        if admin_id == current_admin()["id"]:
            flash("You cannot change your own role. Ask another manager.", "error")
            return redirect(url_for("admins"))
        result = repo.set_admin_role(db, admin_id, role)
        if result == "missing":
            abort(404)
        if result == "last_manager":
            flash(LAST_MANAGER, "error")
        else:
            log.info("admin %s set admin %s to %s", current_admin()["id"], admin_id, role)
            flash("Role changed to %s." % ROLES[role]["name"], "ok")
        return redirect(url_for("admins"))

    @app.post("/admins/<int:admin_id>/two-factor")
    @manager_required
    def admin_two_factor_reset(admin_id: int):
        """For an admin who lost their phone and their recovery codes."""
        if admin_id == current_admin()["id"]:
            flash("To switch off your own two-step sign-in, use My account.", "error")
            return redirect(url_for("admins"))
        other = repo.get_admin(db, admin_id)
        if not other:
            abort(404)
        if repo.two_factor_disable(db, "admins", admin_id) is not None:
            log.info("admin %s switched off two-step sign-in for admin %s", current_admin()["id"], admin_id)
            send_email(other["email"], "admin_two_factor", change="reset", when=now_text(), admin_url=admin_url())
            flash("Two-step sign-in is off for %s. They can log in with their password and switch it on again."
                  % other["email"], "ok")
        return redirect(url_for("admins"))

    @app.post("/admins/<int:admin_id>/delete")
    @manager_required
    def admin_delete(admin_id: int):
        if admin_id == current_admin()["id"]:
            flash("You cannot remove your own admin account.", "error")
            return redirect(url_for("admins"))
        result = repo.delete_admin(db, admin_id)
        if result == "missing":
            abort(404)
        if result == "last_manager":
            flash(LAST_MANAGER, "error")
        else:
            log.info("admin %s removed admin %s", current_admin()["id"], admin_id)
            flash("The admin was removed.", "ok")
        return redirect(url_for("admins"))

    # ------------------------------------------------------------- account

    @app.route("/account", methods=["GET", "POST"])
    @login_required
    def account():
        me = current_admin()
        if request.method == "POST":
            if not password_ok(me, request.form.get("current_password")):
                flash("Your current password is incorrect.", "error")
            elif request.form.get("new_password") != request.form.get("repeat_password"):
                flash("The new passwords do not match.", "error")
            else:
                try:
                    password = check_admin_password(request.form.get("new_password"), me["email"])
                except ValidationError as exc:
                    flash(exc.message, "error")
                else:
                    updated = repo.set_admin_password(db, me["id"], generate_password_hash(password))
                    start_session(updated)          # this browser stays logged in, others are logged out
                    send_email(me["email"], "admin_password_changed", when=now_text(), by_link=False,
                               admin_url=admin_url())
                    log.info("admin %s changed their password", me["id"])
                    flash("Your password was changed. Other sessions were logged out.", "ok")
                    return redirect(url_for("account"))
        return render_template("admin/account.html", pending=repo.admin_pending_email(db, me["id"]),
                               recovery_left=repo.two_factor_recovery_left(db, "admins", me["id"])
                               if me["totp_on_at"] else 0)

    # Two-step sign-in for the logged-in admin. The password (and, once it is on,
    # a code) is checked again for every change.
    def two_factor_proof(me: Dict[str, Any], code_needed: bool) -> bool:
        key = "admin:%d" % me["id"]
        if code_account_limiter.full(key):
            flash("Too many wrong tries. Please wait 15 minutes and try again.", "error")
            return False
        if not password_ok(me, request.form.get("current_password")):
            code_account_limiter.allow(key)
            flash("Your current password is incorrect.", "error")
            return False
        if code_needed and not twofactor.use(db, "admins", me["id"], twofactor.clean_code(request.form.get("code")),
                                             app.config["SECRET_KEY"]):
            code_account_limiter.allow(key)
            flash("That code isn't right, or it was already used. Enter the newest code from your app, or a "
                  "recovery code.", "error")
            return False
        return True

    def show_recovery_codes(codes):
        return render_template("admin/two_factor_codes.html", codes=codes)

    @app.post("/account/two-factor/start")
    @login_required
    def two_factor_start():
        me = current_admin()
        if me["totp_on_at"] or not two_factor_proof(me, code_needed=False):
            return redirect(url_for("account") + "#two-factor")
        repo.two_factor_start(db, "admins", me["id"], twofactor.new_secret())
        session["tf_setup"] = int(time.time())
        return redirect(url_for("two_factor_setup"))

    @app.route("/account/two-factor", methods=["GET", "POST"])
    @login_required
    def two_factor_setup():
        me = current_admin()
        state = repo.two_factor_state(db, "admins", me["id"])
        started = session.get("tf_setup")
        if me["totp_on_at"] or not state["totp_secret"] or not isinstance(started, int) \
                or time.time() - started > twofactor.PENDING_TTL:
            return redirect(url_for("account") + "#two-factor")
        if request.method == "POST":
            if code_account_limiter.full("admin:%d" % me["id"]):
                flash("Too many wrong codes. Please wait 15 minutes and try again.", "error")
            else:
                step = twofactor.matching_step(state["totp_secret"], twofactor.clean_code(request.form.get("code")), 0)
                if step is None:
                    code_account_limiter.allow("admin:%d" % me["id"])
                codes = twofactor.new_recovery_codes()
                epoch = None if step is None else repo.two_factor_enable(
                    db, "admins", me["id"], step, [twofactor.recovery_hash(app.config["SECRET_KEY"], c) for c in codes])
                if epoch is not None:
                    start_session(repo.get_admin(db, me["id"]))     # other sessions are logged out
                    send_email(me["email"], "admin_two_factor", change="on", when=now_text(), admin_url=admin_url())
                    log.info("admin %s switched on two-step sign-in", me["id"])
                    return show_recovery_codes(codes)
                flash("That code isn't right. Check that your phone's time is set automatically, and enter the "
                      "newest code.", "error")
        return render_template("admin/two_factor_setup.html", secret=twofactor.grouped(state["totp_secret"]),
                               uri=twofactor.otpauth_uri(state["totp_secret"], me["email"], "Softcard Admin"))

    @app.post("/account/two-factor/codes")
    @login_required
    def two_factor_codes():
        me = current_admin()
        if not me["totp_on_at"] or not two_factor_proof(me, code_needed=True):
            return redirect(url_for("account") + "#two-factor")
        codes = twofactor.new_recovery_codes()
        repo.two_factor_new_codes(db, "admins", me["id"],
                                  [twofactor.recovery_hash(app.config["SECRET_KEY"], c) for c in codes])
        send_email(me["email"], "admin_two_factor", change="codes", when=now_text(), admin_url=admin_url())
        return show_recovery_codes(codes)

    @app.post("/account/two-factor/disable")
    @login_required
    def two_factor_disable():
        me = current_admin()
        if me["totp_on_at"] and two_factor_proof(me, code_needed=True):
            if repo.two_factor_disable(db, "admins", me["id"]) is not None:
                start_session(repo.get_admin(db, me["id"]))
                send_email(me["email"], "admin_two_factor", change="off", when=now_text(), admin_url=admin_url())
                log.info("admin %s switched off two-step sign-in", me["id"])
                flash("Two-step sign-in is off. Other sessions were logged out.", "ok")
        return redirect(url_for("account") + "#two-factor")

    @app.post("/account/email")
    @login_required
    def account_email():
        me = current_admin()
        new_email = request.form.get("new_email", "")
        if not password_ok(me, request.form.get("current_password")):
            flash("Your current password is incorrect.", "error")
            return redirect(url_for("account"))
        try:
            new_email = clean_email(new_email)
        except ValidationError as exc:
            flash(exc.message, "error")
            return redirect(url_for("account"))
        if new_email == me["email"]:
            flash("That is already your email address.", "error")
        elif repo.get_admin_by_email(db, new_email):
            flash("Another admin already uses %s." % new_email, "error")
        elif not may_send(me["id"], "email"):
            flash("We just sent a link. Please wait a minute before asking again.", "error")
        elif email_link(me, "email", "/confirm-email", EMAIL_CHANGE_TTL, "admin_email_confirm", new_email,
                        new_email=new_email, old_email=me["email"]):
            log.info("admin %s asked to change their email", me["id"])
            flash("We sent a link to %s. Open it to confirm the change; until then you keep using %s."
                  % (new_email, me["email"]), "ok")
        else:
            flash("We couldn't send the email right now. Please try again in a few minutes.", "error")
        return redirect(url_for("account"))

    @app.post("/account/email/cancel")
    @login_required
    def account_email_cancel():
        repo.delete_admin_tokens(db, current_admin()["id"], "email")
        flash("The email change was cancelled.", "ok")
        return redirect(url_for("account"))

    # -------------------------------------------------------------- errors

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        if exc.code == 413 and request.endpoint == "sponsor_add" and can("editor"):
            return sponsors_page(None, LOGO_TOO_LARGE + " (The other fields need to be filled in again.)", "logo"), 413
        return render_template("admin/error.html", code=exc.code, title=exc.name), exc.code

    @app.get("/robots.txt")
    def robots():
        return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")

    return app
