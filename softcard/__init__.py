"""Softcard - professional profiles and contact cards behind a printable QR code.

Two ways to use it:
  /qr           Static QR codes (/qr/wifi, /qr/vcard, /qr/event, ...), built
                entirely in the browser. Nothing is sent to the server; the
                QR code contains the content itself.
  /register     An account with dynamic profiles (PostgreSQL). The QR code
                contains the profile link (/p/<slug>), so the profile can be
                edited at any time without reprinting the code.

The admin panel (admin.py) is a separate Flask app served only on the admin
host (ADMIN_HOST, by default admin.<domain of PUBLIC_BASE_URL>); the main site
has no link to it and no admin routes.

Modules: auth.py (accounts, sessions), profiles.py (dashboard, editor, API,
public profile), events.py (events and their guests), profile_schema.py
(content, plans, vCard), seo.py (static QR pages, sitemap), articles.py and admin_articles.py (articles), ads.py (Google
ads), admin.py (admin panel), legacy.py (1.x cards at /c/<id>), db.py + migrations/ (PostgreSQL).
"""

import datetime as dt
import logging
import os
import secrets
from typing import Optional
from urllib.parse import urlsplit

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import admin, ads, alive, analytics, articles, caching, google_wallet, auth, billing, contacts, events, find_jobs, invitations, job_applications, jobs, legacy, overview, mailings, pricing, profiles, reconcile, referrals, repo, seo, sponsors, usage, wish_occasions, wishes
from .db import Database
from .mailer import Mailer
from .plans import plan_info
from .professions import PROFESSIONS
from .professions import art as profession_art
from .profile_schema import ACCENTS, THEMES, DESIGNS, display_url
from .ratelimit import RateLimiter
from .storage import Storage
from .webassets import asset_url_builder

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(HERE, "web")

CSP_APP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
           "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")
# Questions on the home page.
FAQ = (
    ("Is it really free?", "Yes. The Basic plan is free, without a time limit, and you don't need a payment card. It includes the "
     "profile page, the QR code, a visiting card and an email signature, plus free credits to spend on any feature, such as an "
     "event or an invitation. When they run out, buy more, with no subscription. There is no Softcard branding on any plan. "
     "Premium adds more designs and sections, and has no limits."),
    ("Do people need an app to see my profile?", "No. They scan the code with the phone's camera, and your profile opens in the "
     "browser. It works on iPhone and Android, and without an account."),
    ("What if my phone number or job changes?", "Edit your profile. The QR code stays the same, so scanning a card you have already "
     "printed opens the new details. Only contact QR codes, static QR codes and the text on the card stay as printed."),
    ("What is the difference between a static QR code and a profile?", "A static QR code holds the content itself, such as a link "
     "or a Wi-Fi password, so it can't be changed later. A profile is a web page: its QR code only holds the link, and you "
     "can edit the page at any time."),
    ("Can I get the contact details of the people who scan my code?", "Yes, if they want to share them. Switch on the “Share your "
     "details” button for your profile. Visitors can then send you their name, phone number or email and a message, and you find "
     "them under Contacts. Softcard never collects details of visitors without asking them."),
    ("Can I take the visiting card to any print shop?", "Yes. You download a PDF with both sides at the exact size "
     "(3.5 x 2 in), with bleed and cut marks. Ask for one test card first and scan its codes."),
    ("Who can see my profile?", "Anyone who has the link or scans the QR code. Your login email stays private, and your "
     "profile is kept out of search engines unless you switch that on."),
    ("Can I use Softcard for an event?", "Yes. Create an event under Events, share its private link or QR code, and guests join "
     "without an account. Each guest gets an event card to show at the door, and you see the guest list. You can also download "
     "a flyer to share or print. Basic includes free credits to spend on any feature, such as an event, and you can buy more "
     "when you need them; Premium has no limit."),
    ("What is a live invitation?", "An invitation page for a wedding, engagement, birthday, house party or business occasion. As "
     "your guests scroll, the scenes move and change, and they reply with the Join button. After the date, the page only says "
     "that the invitation has ended."),
    ("What is an Animated Profile?", "A separate page where a 3D character, chosen for your job, introduces you and shows your "
     "details when visitors tap. It has its own link, QR code and visiting card. Premium includes one. If Premium ends, the page "
     "goes out of energy: it shows no details until Premium starts again, and visitors can wish you luck."),
    ("What is a wish card?", "A wish for one person, such as a happy birthday, Eid Mubarak or get well soon. Choose the occasion "
     "and a design, write your message and send the link, or share the card as a picture. It opens at once, a few parts of "
     "the picture move, and it stays live for 7 days. Basic uses a credit for each one; Premium has no limit."),
    ("Who can see my events, invitations and wish cards?", "Only people who have the link or the QR code. They are never shown in search "
     "engines. Your guests' replies are only visible to you."),
    ("What happens if I stop Premium?", "Your profile and its QR codes keep working with the Basic features. Your Premium content "
     "is kept, and it is shown again if you come back."),
)
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
NO_STORE_PAGES = ("/login", "/register", "/account", "/account/credits", "/checkout", "/verify-email", "/reset-password", "/restore-email", "/unsubscribe", "/forgot-password")
# "Last updated" of the legal pages
PRIVACY_UPDATED = "1 January 2027"
TERMS_UPDATED = "1 January 2027"
REFUNDS_UPDATED = "27 December 2026"


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def default_admin_host(public_base: str) -> str:
    host = urlsplit(public_base).hostname if public_base else ""
    return "admin." + host if host else "admin.localhost"


def create_app(config: Optional[dict] = None) -> Flask:
    app = Flask(__name__, static_folder=os.path.join(WEB_DIR, "assets"), static_url_path="/assets",
                template_folder="templates")
    app.session_interface = caching.SessionInterface()
    public_base = os.environ.get("PUBLIC_BASE_URL", "")
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", ""),
        DATABASE_URL=os.environ.get("DATABASE_URL", ""),
        DATA_DIR=os.environ.get("DATA_DIR", "/data"),
        PUBLIC_BASE_URL=public_base,
        UPGRADE_URL=os.environ.get("UPGRADE_URL", ""),
        SUPPORT_EMAIL=os.environ.get("SUPPORT_EMAIL", "") or "support@softcard.online",
        SMTP_HOST=os.environ.get("SMTP_HOST", ""),
        SMTP_PORT=_env_int("SMTP_PORT", 587),
        SMTP_USER=os.environ.get("SMTP_USER", ""),
        SMTP_PASS=os.environ.get("SMTP_PASS", ""),
        MAIL_FROM=os.environ.get("MAIL_FROM", ""),
        GOOGLE_CLIENT_ID=os.environ.get("GOOGLE_CLIENT_ID", ""),
        GOOGLE_CLIENT_SECRET=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
        GOOGLE_WALLET_ISSUER_ID=os.environ.get("GOOGLE_WALLET_ISSUER_ID", "").strip(),
        GOOGLE_WALLET_KEY=os.environ.get("GOOGLE_WALLET_KEY", ""),
        GOOGLE_WALLET_ONLY=os.environ.get("GOOGLE_WALLET_ONLY", ""),
        PADDLE_ENV="production" if os.environ.get("PADDLE_ENV", "").strip() == "production" else "sandbox",
        PADDLE_CLIENT_TOKEN=os.environ.get("PADDLE_CLIENT_TOKEN", "").strip(),
        PADDLE_API_KEY=os.environ.get("PADDLE_API_KEY", "").strip(),
        PADDLE_WEBHOOK_SECRET=os.environ.get("PADDLE_WEBHOOK_SECRET", "").strip(),
        # Prices: used until they are saved in the admin panel (pricing.py).
        PADDLE_PRICE_MONTHLY=os.environ.get("PADDLE_PRICE_MONTHLY", "").strip(),
        PADDLE_PRICE_YEARLY=os.environ.get("PADDLE_PRICE_YEARLY", "").strip(),
        PADDLE_SPONSOR=os.environ.get("PADDLE_SPONSOR", "").strip(),
        PREMIUM_PRICE_MONTHLY=os.environ.get("PREMIUM_PRICE_MONTHLY", "").strip() or "$2",
        PREMIUM_PRICE_YEARLY=os.environ.get("PREMIUM_PRICE_YEARLY", "").strip() or "$10",
        PREMIUM_TRIAL_DAYS=max(0, _env_int("PREMIUM_TRIAL_DAYS", 7)),
        SPONSOR_PRICE=os.environ.get("SPONSOR_PRICE", "").strip(),
        SPONSOR_DURATION=os.environ.get("SPONSOR_DURATION", "").strip(),
        SPONSOR_MAX=os.environ.get("SPONSOR_MAX", "").strip(),
        REGISTER_RATE_PER_HOUR=_env_int("REGISTER_RATE_PER_HOUR", 10),
        LOGIN_RATE_PER_15MIN=_env_int("LOGIN_RATE_PER_15MIN", 20),
        TRUST_PROXY=os.environ.get("TRUST_PROXY", "1") == "1",
        APP_VERSION=os.environ.get("APP_VERSION", "dev"),
        MAX_CONTENT_LENGTH=1024 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=3600,
        SESSION_COOKIE_NAME="qrc_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=public_base.startswith("https://"),
        PERMANENT_SESSION_LIFETIME=dt.timedelta(days=30),
        ADMIN_HOST=os.environ.get("ADMIN_HOST", ""),
        ADMIN_LOGIN_RATE_PER_15MIN=_env_int("ADMIN_LOGIN_RATE_PER_15MIN", 10),
    )
    if config:
        app.config.update(config)
    if not app.config["ADMIN_HOST"]:
        app.config["ADMIN_HOST"] = default_admin_host(app.config["PUBLIC_BASE_URL"])
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set (a long random string; see infra/.env.example).")
    if not app.config["DATABASE_URL"]:
        raise RuntimeError("DATABASE_URL is not set, e.g. postgresql://user:password@host:5432/qrcontact")
    app.logger.setLevel(logging.INFO)

    db = Database(app.config["DATABASE_URL"])
    applied = db.migrate()
    if applied:
        app.logger.info("applied migrations: %s", ", ".join(applied))
    app.extensions["softcard.db"] = db
    app.extensions["softcard.storage"] = Storage(app.config["DATA_DIR"])
    app.extensions["softcard.mailer"] = Mailer(app.config)
    if not app.config["SMTP_HOST"]:
        app.logger.warning("SMTP_HOST is not set: emails (verification codes, password links) are only logged")
    app.extensions["softcard.limits"] = {
        "register": RateLimiter(app.config["REGISTER_RATE_PER_HOUR"]),
        "login": RateLimiter(app.config["LOGIN_RATE_PER_15MIN"], 900),
        "verify": RateLimiter(30, 900),        # code guesses per IP
        "email": RateLimiter(10, 3600),        # codes and password links per IP and per account
        "sponsor": RateLimiter(10, 3600),      # sponsor forms per IP
        "save": RateLimiter(1, 20),            # counts one saved contact per profile and visitor in 20 seconds
        "address": RateLimiter(30, 3600),      # choosing a profile address, per account
        "alive_wish": RateLimiter(20, 3600),   # "Wish me luck" on alive profiles, per IP
        "alive_open": RateLimiter(200, 3600),  # sections opened on alive profiles, counted per IP
        "alive_save": RateLimiter(120, 3600),  # saving an alive profile in the creator, per account
        "share_visitor": RateLimiter(30, 3600),    # details sent to profile owners, per IP
        "share_profile": RateLimiter(100, 3600),   # and per profile
        "share_email": RateLimiter(10, 3600),      # emails about them, per owner
        "confirm": RateLimiter(40, 900),       # questions to Paddle about a payment, per IP
        "wallet": RateLimiter(30, 3600),       # cards sent to Google Wallet, per account
        "two_factor": RateLimiter(30, 900),    # wrong two-step sign-in codes, per IP
        "two_factor_account": RateLimiter(10, 900),    # and per account (twofactor.WRONG_PER_ACCOUNT)
        "event_visitor": RateLimiter(30, 3600),    # joining events and "Can't come", per IP
        "event_join": RateLimiter(300, 3600),      # people joining one event
        "event_email": RateLimiter(30, 3600),      # emails to an event's owner about guests and replies, per owner
        "invite_reply": RateLimiter(300, 3600),    # replies to one invitation
        "invite_photo": RateLimiter(60, 3600),     # photos uploaded for invitations, per account
        "job_report": RateLimiter(10, 3600),       # "Report this job", per IP
        "job_apply_visitor": RateLimiter(20, 3600),    # job applications and resent emails, per IP
        "job_apply_email": RateLimiter(10, 3600),      # and per email address
        "job_apply_job": RateLimiter(500, 3600),       # applications to one job
        "job_track": RateLimiter(120, 900),            # tracking pages and their buttons, per IP
        "wish_open": RateLimiter(5, 3600),             # opens of one wish card counted, per IP
    }

    app.register_blueprint(auth.bp)
    app.register_blueprint(profiles.bp)
    app.register_blueprint(contacts.bp)
    app.register_blueprint(events.bp)
    app.register_blueprint(invitations.bp)
    app.register_blueprint(jobs.bp)
    app.register_blueprint(job_applications.bp)
    app.register_blueprint(find_jobs.bp)
    app.register_blueprint(overview.bp)
    app.register_blueprint(google_wallet.bp)
    app.register_blueprint(legacy.bp)
    app.register_blueprint(billing.bp)
    app.register_blueprint(sponsors.bp)
    app.register_blueprint(seo.bp)
    app.register_blueprint(articles.bp)
    app.register_blueprint(ads.bp)
    app.register_blueprint(mailings.bp)
    app.register_blueprint(referrals.bp)
    app.register_blueprint(alive.bp)
    app.register_blueprint(wishes.bp)
    analytics.init_app(app)

    # Requests for the admin host go to the admin panel, everything else to the site.
    admin_app = admin.create_admin_app(app.config, db)
    app.extensions["softcard.admin"] = admin_app
    admin_app.extensions["softcard.mailer"] = app.extensions["softcard.mailer"]
    app.wsgi_app = admin.HostDispatcher(app.wsgi_app, admin_app, app.config["ADMIN_HOST"])
    if app.config["TRUST_PROXY"]:
        # Behind exactly one reverse proxy (Caddy): trust its X-Forwarded-* headers.
        # Outermost, so the admin host check sees the real host and scheme.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    if not app.config["TESTING"]:
        reconcile.start(app)
        mailings.start(app)
        google_wallet.start(app)
        events.start(app)
        invitations.start(app)
        wishes.start(app)
        job_applications.start(app)

    # ------------------------------------------------------------ templates

    asset = asset_url_builder(app.config["APP_VERSION"])
    app.extensions["softcard.asset"] = asset

    def account_menu():
        """The account button in the header: the account picture (Account page) or initials, and the name from the email.
        Profile photos aren't used, because a profile can be for someone else."""
        user = auth.current_user()
        if not user:
            return None
        name = user["email"].split("@")[0]
        letters = [w[0] for w in name.replace(".", " ").replace("_", " ").replace("-", " ").split() if w[:1].isalnum()]
        return {"name": name, "email": user["email"], "initials": ("".join(letters[:2]) or name[:1] or "?").upper(),
                "photo": "/account/picture.jpg?v=%d" % int(user["avatar_at"].timestamp()) if user["avatar_at"] else ""}

    def app_nav():
        """The sidebar of the signed-in pages (/dashboard..., /account): what the account uses. None elsewhere."""
        user = auth.current_user()
        if not user or not user["verified"] or not (request.path.startswith("/dashboard/") or request.path in ("/dashboard", "/account", "/account/credits")):
            return None
        return {"profiles": repo.count_profiles(db, user["id"]), "max_profiles": user["plan_info"]["max_profiles"],
                "events": repo.count_events(db, user["id"]), "invitations": repo.count_invitations(db, user["id"]), "wishes": repo.count_wishes(db, user["id"]),
                "jobs": repo.count_jobs(db, user["id"]),
                "credits": usage.credits(user),
                "contacts": contacts.new_contacts(), "plan": user["plan_info"]}

    @app.context_processor
    def template_globals():
        return {
            "asset": asset,
            "current_user": auth.current_user,
            "accents": ACCENTS,
            "themes": THEMES,
            "professions": PROFESSIONS,
            "profession_art": profession_art,
            "plans": {"free": plan_info("free"), "premium": plan_info("premium")},
            "email_on": usage.email_on,
            "prices": pricing.premium_prices(),
            "trial_days": pricing.trial_days(),
            "checkout_enabled": billing.checkout_enabled(),
            "sponsor_offer": sponsors.offer(),
            "year": dt.date.today().year,
            "support_email": app.config["SUPPORT_EMAIL"],
            "public_page": seo.public_page,
            "ad_settings": ads.settings,
            "new_contacts": contacts.new_contacts,
            "app_nav": app_nav,
            "account_menu": account_menu,
            "ad_nonce": ads.nonce,
            "script_nonce": ads.script_nonce,
            "has_articles": lambda: bool(repo.live_articles(db, 1)),
        }

    @app.template_filter("date")
    def format_date(value) -> str:
        return "%d %s" % (value.day, value.strftime("%b %Y")) if value else ""

    # ---------------------------------------------------- request hardening

    @app.before_request
    def csrf_guard():
        """State-changing API calls must be same-origin JSON requests.

        Browsers cannot send application/json cross-site without a CORS
        preflight (which this app never grants), and session cookies are
        SameSite=Lax; the Origin check is a further layer.
        """
        if request.method in SAFE_METHODS or not request.path.startswith("/api/"):
            return None
        if request.mimetype != "application/json":
            return auth.api_error("Requests must be sent as JSON.", 415)
        origin = request.headers.get("Origin")
        allowed = {request.host_url.rstrip("/"), app.config["PUBLIC_BASE_URL"].rstrip("/")}
        if origin and origin.rstrip("/") not in allowed:
            return auth.api_error("Cross-site requests are not allowed.", 403)
        return None

    @app.after_request
    def security_headers(resp: Response) -> Response:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if resp.mimetype == "text/html" and "Content-Security-Policy" not in resp.headers:
            resp.headers["Content-Security-Policy"] = ads.csp() or CSP_APP
            if ads.nonce():
                resp.headers["Cache-Control"] = "private, no-cache"      # the nonce is only for this visit
        if request.path.startswith(("/api/", "/dashboard", "/auth/")) or request.path in NO_STORE_PAGES:
            resp.headers["Cache-Control"] = caching.PRIVATE
        if request.path in ("/reset-password", "/restore-email", "/unsubscribe"):
            resp.headers["Referrer-Policy"] = "no-referrer"      # the link token must not leak
        return caching.cache_headers(resp)

    # --------------------------------------------------------------- pages

    @app.get("/")
    def landing():
        return render_template("landing.html", sponsors=sponsors.home_sponsors(), faq=FAQ, ad=ads.banner("home"),
                               profile_designs=len(DESIGNS) - 1, card_designs=sum(d[2] for d in profiles.CARD_DESIGNS),
                               qr_url=profiles.base_url() + "/", site_name=display_url(profiles.base_url()),
                               trial_days=pricing.offer_to(auth.current_user())["trial_days"], contacts_shown=contacts.BASIC_SHOWN,
                               free_credits=usage.free_credits(), wish_count=len(wish_occasions.OCCASIONS),
                               wish_cost=usage.COSTS["wish"])

    @app.get("/privacy")
    def privacy():
        return render_template("legal/privacy.html", updated=PRIVACY_UPDATED)

    @app.get("/refunds")
    def refunds():
        return render_template("legal/refunds.html", updated=REFUNDS_UPDATED)

    @app.get("/terms")
    def terms():
        return render_template("legal/terms.html", updated=TERMS_UPDATED)

    @app.get("/favicon.ico")
    def favicon():
        return app.send_static_file("images/favicon.ico")

    @app.get("/site.webmanifest")
    def webmanifest():
        resp = jsonify(
            name="Softcard", short_name="Softcard", start_url="/", display="standalone",
            background_color="#ffffff", theme_color="#0b3d3a",
            icons=[{"src": "/assets/images/icon-192.png", "sizes": "192x192", "type": "image/png"},
                   {"src": "/assets/images/icon-512.png", "sizes": "512x512", "type": "image/png"}])
        resp.mimetype = "application/manifest+json"
        return resp

    @app.get("/healthz")
    def healthz():
        ok = db.ping()
        return jsonify(status="ok" if ok else "degraded", database=ok,
                       version=app.config["APP_VERSION"]), (200 if ok else 503)

    @app.get("/version")
    def version():
        return jsonify(version=app.config["APP_VERSION"])

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        if request.path.startswith("/api/"):
            message = "The request is too large." if exc.code == 413 else (exc.description or "Error")
            return auth.api_error(message, exc.code or 500)
        resp = Response(render_template("error.html", code=exc.code, title=exc.name), status=exc.code)
        resp.headers["Content-Security-Policy"] = legacy.CSP_CARD
        return resp

    return app


def dev_secret() -> str:
    return secrets.token_urlsafe(32)
