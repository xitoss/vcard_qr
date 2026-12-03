"""Cards created with QR Contact 1.x (anonymous, stored as .vcf files).

New cards can no longer be created this way, but printed QR codes keep
working forever:

  GET    /c/<id>              iPhone/iPad Safari -> the vCard itself (iOS shows the
                              contact card with "Create New Contact"); everything
                              else -> a contact page with a "Save contact" button
  GET    /c/<id>.vcf          the vCard (?download=1 forces a file download)
  DELETE /api/contacts/<id>   delete with the private delete token {token}
"""

import re
from urllib.parse import quote

from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request

from .auth import api_error
from .profile_schema import initials
from .vcard import file_slug, read_vcard

bp = Blueprint("legacy", __name__)

VCARD_MIME = "text/x-vcard; charset=utf-8"
IOS_RE = re.compile(r"\b(iPhone|iPad|iPod)\b")
# iOS browsers/in-app views that cannot show a vCard inline get the contact page.
IOS_NO_INLINE_RE = re.compile(r"CriOS|FxiOS|EdgiOS|OPiOS|FBAN|FBAV|Instagram|Line/|GSA/|Snapchat|LinkedInApp")
CSP_CARD = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'none'; "
            "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def storage():
    return current_app.extensions["qrcontact.storage"]


def vcard_response(text: str, download: bool) -> Response:
    resp = Response(text, mimetype="text/x-vcard")
    resp.headers["Content-Type"] = VCARD_MIME
    name = file_slug(read_vcard(text)["name"]) + ".vcf"
    disposition = "attachment" if download else "inline"
    resp.headers["Content-Disposition"] = "%s; filename=\"%s\"; filename*=UTF-8''%s" % (
        disposition, name, quote(name))
    resp.headers["Cache-Control"] = "public, max-age=300"
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


@bp.delete("/api/contacts/<cid>")
def delete_contact(cid: str):
    data = request.get_json(silent=True) or {}
    if not storage().delete(cid, data.get("token", "")):
        return api_error("This card does not exist, or the delete link is not valid.", 404)
    current_app.logger.info("deleted legacy contact %s", cid)
    return jsonify(deleted=True)


@bp.get("/c/<path:name>")
def contact(name: str):
    is_file = name.endswith(".vcf")
    cid = name[:-4] if is_file else name
    text = storage().read(cid)
    if text is None:
        abort(404)
    if is_file:
        return vcard_response(text, request.args.get("download") == "1")

    ua = request.headers.get("User-Agent", "")
    if IOS_RE.search(ua) and not IOS_NO_INLINE_RE.search(ua):
        resp = vcard_response(text, False)
        resp.headers["Vary"] = "User-Agent"
        resp.headers["Cache-Control"] = "private, max-age=300"
        return resp

    card = read_vcard(text)
    if not re.fullmatch(r"[A-Za-z0-9+/]{4,}={0,2}", card["photo"] or ""):
        card["photo"] = ""
    resp = Response(render_template(
        "card.html", card=card, cid=cid, initials=initials(card["name"]),
        role=" · ".join(x for x in (card["title"], card["department"], card["org"]) if x),
    ))
    resp.headers["Content-Security-Policy"] = CSP_CARD
    resp.headers["Vary"] = "User-Agent"
    resp.headers["Cache-Control"] = "private, max-age=300"
    return resp
