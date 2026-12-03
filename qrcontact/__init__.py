"""QR Contact - digital business cards with a printable QR code.

Routes
  GET    /                    the form (single-page app)
  POST   /api/contacts        create a contact  -> {id, url, vcf_url, delete_token}
  DELETE /api/contacts/<id>   delete a contact (needs the private delete token)
  GET    /c/<id>              what the QR code opens:
                                 iPhone/iPad Safari -> the vCard itself (iOS shows
                                 the contact card with photo and "Create New Contact")
                                 everything else    -> a contact page with photo and a
                                 "Save to contacts" button
  GET    /c/<id>.vcf          the vCard (?download=1 forces a file download)
  GET    /healthz             health check
"""

import os
import re
import uuid
import base64
import unicodedata
from typing import Optional
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .photo import process_photo
from .ratelimit import RateLimiter
from .storage import Storage, valid_id
from .validation import ValidationError, validate_contact
from .vcard import build_vcard, read_vcard

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(HERE, "web")

VCARD_MIME = "text/x-vcard; charset=utf-8"
IOS_RE = re.compile(r"\b(iPhone|iPad|iPod)\b")
# iOS browsers/in-app views that cannot show a vCard inline get the contact page.
IOS_NO_INLINE_RE = re.compile(r"CriOS|FxiOS|EdgiOS|OPiOS|FBAN|FBAV|Instagram|Line/|GSA/|Snapchat|LinkedInApp")

CSP_APP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
           "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")
CSP_CARD = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def file_slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_name).strip("-")[:60]
    return slug or "contact"


def create_app(config: Optional[dict] = None) -> Flask:
    app = Flask(__name__, static_folder=os.path.join(WEB_DIR, "assets"), static_url_path="/assets")
    app.config.update(
        DATA_DIR=os.environ.get("DATA_DIR", "/data"),
        PUBLIC_BASE_URL=os.environ.get("PUBLIC_BASE_URL", ""),
        RATE_LIMIT_PER_HOUR=_env_int("RATE_LIMIT_PER_HOUR", 10),
        MAX_CONTACTS=_env_int("MAX_CONTACTS", 100000),
        TRUST_PROXY=os.environ.get("TRUST_PROXY", "1") == "1",
        APP_VERSION=os.environ.get("APP_VERSION", "dev"),
        MAX_CONTENT_LENGTH=512 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=3600,
    )
    if config:
        app.config.update(config)
    if app.config["TRUST_PROXY"]:
        # Behind exactly one reverse proxy (Caddy): trust its X-Forwarded-* headers.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    storage = Storage(app.config["DATA_DIR"])
    limiter = RateLimiter(app.config["RATE_LIMIT_PER_HOUR"])

    def base_url() -> str:
        configured = app.config["PUBLIC_BASE_URL"].rstrip("/")
        return configured or request.host_url.rstrip("/")

    def api_error(message: str, status: int, field: str = ""):
        body = {"error": message}
        if field:
            body["field"] = field
        return jsonify(body), status

    @app.after_request
    def security_headers(resp: Response) -> Response:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if resp.mimetype == "text/html" and "Content-Security-Policy" not in resp.headers:
            resp.headers["Content-Security-Policy"] = CSP_APP
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------------ pages

    @app.get("/")
    def index():
        resp = send_from_directory(WEB_DIR, "index.html", max_age=0)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=app.config["APP_VERSION"])

    @app.get("/version")
    def version():
        return jsonify(version=app.config["APP_VERSION"])

    # -------------------------------------------------------------------- API

    @app.post("/api/contacts")
    def create_contact():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return api_error("Invalid request.", 400)
        if data.get("homepage"):                     # honeypot field, invisible to people
            return api_error("Invalid request.", 400)
        if data.get("consent") is not True:
            return api_error("Please confirm that these details may be published.", 400, "consent")
        if not limiter.allow(request.remote_addr or "unknown"):
            return api_error("Too many cards created from your network. Please try again in an hour.", 429)
        if storage.count() >= app.config["MAX_CONTACTS"]:
            return api_error("The service is not accepting new cards right now.", 503)
        try:
            contact = validate_contact(data)
            photo = process_photo(data.get("photo"))
        except ValidationError as exc:
            return api_error(exc.message, 400, exc.field)

        photo_b64 = base64.b64encode(photo).decode("ascii") if photo else None
        vcf = build_vcard(contact, str(uuid.uuid4()), photo_b64)
        cid, token = storage.create(vcf)
        root = base_url()
        app.logger.info("created contact %s", cid)
        return jsonify(
            id=cid,
            url="%s/c/%s" % (root, cid),
            vcf_url="%s/c/%s.vcf" % (root, cid),
            delete_token=token,
        ), 201

    @app.delete("/api/contacts/<cid>")
    def delete_contact(cid: str):
        data = request.get_json(silent=True) or {}
        if not storage.delete(cid, data.get("token", "")):
            return api_error("This card does not exist, or the delete link is not valid.", 404)
        app.logger.info("deleted contact %s", cid)
        return jsonify(deleted=True)

    # --------------------------------------------------------------- contacts

    def vcard_response(cid: str, text: str, download: bool) -> Response:
        resp = Response(text, mimetype="text/x-vcard")
        resp.headers["Content-Type"] = VCARD_MIME
        name = file_slug(read_vcard(text)["name"]) + ".vcf"
        disposition = "attachment" if download else "inline"
        resp.headers["Content-Disposition"] = "%s; filename=\"%s\"; filename*=UTF-8''%s" % (
            disposition, name, quote(name))
        resp.headers["Cache-Control"] = "public, max-age=300"
        resp.headers["Access-Control-Allow-Origin"] = "*"
        return resp

    @app.get("/c/<path:name>")
    def contact(name: str):
        is_file = name.endswith(".vcf")
        cid = name[:-4] if is_file else name
        if not valid_id(cid):
            abort(404)
        text = storage.read(cid)
        if text is None:
            abort(404)
        if is_file:
            return vcard_response(cid, text, request.args.get("download") == "1")

        ua = request.headers.get("User-Agent", "")
        if IOS_RE.search(ua) and not IOS_NO_INLINE_RE.search(ua):
            # iOS Safari opens a vCard as a contact card (photo included).
            resp = vcard_response(cid, text, False)
            resp.headers["Vary"] = "User-Agent"
            resp.headers["Cache-Control"] = "private, max-age=300"
            return resp

        card = read_vcard(text)
        if not re.fullmatch(r"[A-Za-z0-9+/]{4,}={0,2}", card["photo"] or ""):
            card["photo"] = ""
        resp = Response(render_template(
            "card.html", card=card, cid=cid,
            role=" · ".join(x for x in (card["title"], card["department"], card["org"]) if x),
            initials="".join(w[0] for w in card["name"].split()[:2]).upper() or "?",
        ))
        resp.headers["Content-Security-Policy"] = CSP_CARD
        resp.headers["Vary"] = "User-Agent"
        resp.headers["Cache-Control"] = "private, max-age=300"
        return resp

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        if request.path.startswith("/api/"):
            message = "The request is too large." if exc.code == 413 else (exc.description or "Error")
            return api_error(message, exc.code or 500)
        resp = Response(render_template("error.html", code=exc.code, title=exc.name), status=exc.code)
        resp.headers["Content-Security-Policy"] = CSP_CARD
        return resp

    return app
