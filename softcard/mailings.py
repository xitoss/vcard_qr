"""Emails to all users: the text, the background sending, and switching them off.

  notice   privacy policy, terms, refunds, prices: every user with a confirmed address
  news     new features: only users who switched it on (off by default)

  PUT  /api/account/news          {"on": true | false}
  GET  /unsubscribe?token=...     the link in every news email: asks first, because mail scanners open links
  POST /unsubscribe?token=...     switches news off; also the one-click button of mail apps (RFC 8058)

They are written and started in the admin panel (admin_mailings.py). A thread
sends one email every PACE seconds, and at most mailing_settings.per_day in 24
hours, because the mail provider's limit also counts verification codes. The
progress is in the database, so a restart continues where it stopped.
"""

import hashlib
import hmac
import logging
import re
import threading
from typing import Any, Dict, Optional

from flask import Blueprint, Flask, current_app, jsonify, render_template, request
from markdown_it import MarkdownIt
from markupsafe import Markup

from . import repo
from .auth import api_error, api_login_required, client_ip, current_user, db, limited
from .mailer import Mailer
from .validation import ValidationError, check_text, normalize_text

log = logging.getLogger(__name__)
bp = Blueprint("mailings", __name__)

KINDS = {
    "notice": {"name": "Important notice", "about": "Privacy policy, terms, refunds or prices. Goes to every user with a confirmed "
                                                    "email address, and nobody can switch it off. Not for advertising."},
    "news": {"name": "New features", "about": "Goes only to users who switched on emails about new features in their account. "
                                              "Every email has a link to switch them off."},
}
SUBJECT_MAX, BODY_MAX = 110, 10_000
PER_DAY_MAX = 100_000
PACE = 15                    # seconds between two emails
RETRY_MINUTES = 15           # after a problem with the mail server
FAILURES_IN_A_ROW = 5        # refused addresses: then somebody should look at it
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
STYLES = {
    "p": "margin:0 0 14px;", "h2": "margin:26px 0 10px; font-size:18px; line-height:1.35; color:#0b3d3a;",
    "h3": "margin:22px 0 8px; font-size:16px; line-height:1.4; color:#0b3d3a;",
    "ul": "margin:0 0 14px; padding-left:22px;", "ol": "margin:0 0 14px; padding-left:22px;", "li": "margin:0 0 6px;",
    "blockquote": "margin:0 0 14px; padding:2px 0 2px 14px; border-left:3px solid #99f6e4; color:#475569;",
    "a": "color:#0f766e;", "hr": "margin:22px 0; border:0; border-top:1px solid #e2e8f0;",
}


# -------------------------------------------------------------------- text

def _adapt(state) -> None:
    """Inline styles, because email programs ignore stylesheets, and links with the full address."""
    base = state.env.get("base_url", "")
    for t in state.tokens:
        if t.type in ("heading_open", "heading_close"):
            t.tag = "h2" if t.tag in ("h1", "h2") else "h3"
        for c in [t] + (t.children or []):
            if c.nesting >= 0 and c.tag in STYLES:
                c.attrSet("style", STYLES[c.tag])
            if c.type == "link_open" and str(c.attrGet("href")).startswith("/"):
                c.attrSet("href", base + str(c.attrGet("href")))


MD = MarkdownIt("js-default", {"html": False, "breaks": True}).disable(["code", "fence", "table", "image"])
MD.core.ruler.push("softcard_email", _adapt)


def body_html(body: str, base_url: str) -> Markup:
    return Markup(MD.render(body, {"base_url": base_url}))


def body_text(body: str, base_url: str) -> str:
    """The same for email programs that show plain text."""
    out, lists, prefix = [], [], ""
    for t in MD.parse(body, {"base_url": base_url}):
        if t.type in ("bullet_list_open", "ordered_list_open"):
            lists.append(int(t.attrGet("start") or 1) if t.type[0] == "o" else 0)
        elif t.type in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
            if not lists:
                out.append("")
        elif t.type == "list_item_open":
            prefix = "  " * (len(lists) - 1) + ("%d. " % lists[-1] if lists[-1] else "- ")
            lists[-1] += 1 if lists[-1] else 0
        elif t.type == "hr":
            out += ["----", ""]
        elif t.type == "inline":
            text, href, start = "", "", 0
            for c in t.children or []:
                if c.type in ("softbreak", "hardbreak"):
                    text += "\n"
                elif c.type == "link_open":
                    href, start = str(c.attrGet("href")), len(text)
                elif c.type == "link_close":
                    label, target = text[start:], href[7:] if href.startswith("mailto:") else href
                    text = text[:start] + (target if label == target else "%s (%s)" % (label, target))
                else:
                    text += c.content
            out.append(prefix + text)
            prefix = ""
            if not lists:
                out.append("")
    return "\n".join(out).strip()


def validate(form: Dict[str, Any], complete: bool) -> Dict[str, str]:
    """The fields of the editor, cleaned. A draft may be unfinished, an email that is sent may not."""
    subject = check_text("subject", "The subject", normalize_text(form.get("subject")), SUBJECT_MAX, True)
    body = CONTROL_RE.sub("", str(form.get("body") or "").replace("\r\n", "\n").replace("\r", "\n")).strip()
    if len(body) > BODY_MAX:
        raise ValidationError("The text is too long: %d of at most %d characters. Write an article and link to it."
                              % (len(body), BODY_MAX), "body")
    if complete and not body:
        raise ValidationError("Write the text first.", "body")
    return {"subject": subject, "body": body}


# --------------------------------------------------------------- messages

def _signature(user_id: int) -> str:
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, b"news-off:%d" % user_id, hashlib.sha256).hexdigest()[:32]


def unsubscribe_token(user_id: int) -> str:
    """Works as long as the account exists: an old email must still be able to switch them off."""
    return "%d.%s" % (user_id, _signature(user_id))


def _token_user(token: Any) -> Optional[int]:
    user_id, _, signature = str(token or "").partition(".")
    if not re.fullmatch(r"[0-9]{1,18}", user_id) or not hmac.compare_digest(signature.encode(), _signature(int(user_id)).encode()):
        return None
    return int(user_id)


def values(mailing: Dict[str, Any], base_url: str, to: str, token: str = "") -> Dict[str, Any]:
    """What templates/email/notice.* and news.* need."""
    return {"subject": mailing["subject"], "html": body_html(mailing["body"], base_url), "text": body_text(mailing["body"], base_url),
            "to": to, "base_url": base_url, "support_email": current_app.config["SUPPORT_EMAIL"],
            "unsubscribe_url": "%s/unsubscribe?token=%s" % (base_url, token)}


def message(mailer: Mailer, mailing: Dict[str, Any], to: str, base_url: str, token: str):
    content = values(mailing, base_url, to, token)
    msg = mailer.build(to, mailing["kind"], content)
    if mailing["kind"] == "news":
        msg["List-Unsubscribe"] = "<%s>" % content["unsubscribe_url"]
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    return msg


# ----------------------------------------------------------------- sending

def send_next() -> str:
    """Send one email, if one is waiting and the limits allow it. Needs an app context."""
    mailing = repo.claim_mailing_recipient(db())
    if not mailing:
        return "nothing"
    mailing_id, user_id, detail = mailing["id"], mailing["user_id"], ""
    if not mailing["email"]:                      # deleted, or switched off since the start
        result = "skipped"
    else:
        mailer: Mailer = current_app.extensions["softcard.mailer"]
        result, detail = mailer.try_send(message(mailer, mailing, mailing["email"], mailing["base_url"], unsubscribe_token(user_id)))
    if result == "later":                         # not this person's fault: the same one again later
        repo.finish_mailing_recipient(db(), mailing_id, user_id, "waiting")
        repo.delay_mailing(db(), mailing_id, "The mail server had a problem: " + detail, RETRY_MINUTES)
    elif result == "refused":                     # the provider doesn't accept the email itself, or a limit is reached
        repo.finish_mailing_recipient(db(), mailing_id, user_id, "waiting")
        repo.pause_mailing(db(), mailing_id, "The mail server refused the email: " + detail)
    else:
        repo.finish_mailing_recipient(db(), mailing_id, user_id, result)
        if result == "failed" and repo.mailing_failures_in_a_row(db(), mailing_id, FAILURES_IN_A_ROW):
            repo.pause_mailing(db(), mailing_id, "%d addresses in a row were refused. The last answer of the mail server: %s"
                               % (FAILURES_IN_A_ROW, detail))
    log.log(logging.INFO if result in ("sent", "skipped") else logging.WARNING, "mailing %s, user %s: %s %s",
            mailing_id, user_id, result, detail)
    return result


def start(app: Flask) -> None:
    def loop() -> None:
        while not stop.wait(PACE):
            try:
                with app.app_context():
                    send_next()
            except Exception:                     # for example the database restarting: try again next time
                log.exception("sending the emails to all users failed")

    stop = threading.Event()
    threading.Thread(target=loop, name="mailings", daemon=True).start()


# ------------------------------------------------------------- on and off

@bp.put("/api/account/news")
@api_login_required
def api_news():
    body = request.get_json(silent=True)
    on = body.get("on") if isinstance(body, dict) else None
    if not isinstance(on, bool):
        return api_error("Invalid request.", 400)
    repo.set_news(db(), current_user()["id"], on)
    return jsonify(on=on)


@bp.get("/unsubscribe")
def unsubscribe_page():
    token = request.args.get("token", "")
    user_id = _token_user(token)
    return render_template("auth/unsubscribe.html", done="done" in request.args, token=token, valid=user_id is not None and repo.get_user(db(), user_id) is not None)


@bp.post("/unsubscribe")
def unsubscribe():
    user_id = _token_user(request.args.get("token"))
    if user_id is None:
        if limited("verify", client_ip()):
            return api_error("Too many attempts. Please wait a few minutes and try again.", 429)
        return api_error("This link isn't complete. Open it from the email again, or use the switch on your account page.", 400)
    repo.set_news(db(), user_id, False)
    return jsonify(redirect="/unsubscribe?done")
