"""Outgoing email: one template pair per message type, sent over SMTP.

Every message type is listed in EMAILS with its subject. Its body lives in
templates/email/<type>.html and templates/email/<type>.txt, both extending
email/_base.*, so all messages share one layout. To add a message type:

  1. add an entry to EMAILS,
  2. create templates/email/<type>.html and .txt,
  3. call send_email(to, "<type>", **values).

Without SMTP_HOST (local development, tests) nothing is sent: the message is
logged and kept in Mailer.outbox.
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr
from typing import Any, Dict, List

from flask import current_app, has_request_context, render_template, request

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailType:
    subject: str      # str.format()-ed with the template values
    about: str        # what the message is for (documentation only)


EMAILS: Dict[str, EmailType] = {
    "verify_email": EmailType("{code} is your Softcard verification code",
                              "6-digit code to confirm the email address of a new account."),
    "password_reset": EmailType("Reset your Softcard password",
                                "Link to choose a new password (account has a password)."),
    "password_set": EmailType("Set a password for your Softcard account",
                              "Answer to 'Forgot password' for an account that signs in with Google only."),
    "password_changed": EmailType("Your Softcard password was changed",
                                  "Security notice after a password change or reset."),
    "email_change": EmailType("{code} is your code for your new Softcard email address",
                              "6-digit code sent to the new address when a user changes their email."),
    "email_changed": EmailType("The email address of your Softcard account was changed",
                               "Security notice to the old address, with a link that undoes the change."),
    "google_linked": EmailType("Google sign-in was added to your Softcard account",
                               "Security notice when a Google account is connected to an existing account."),
    "contact_received": EmailType("{name} shared their details with you on Softcard",
                                  "To the owner of a profile, when a visitor used 'Share your details'."),
    # Admin panel accounts (separate from user accounts).
    "admin_password_reset": EmailType("Reset your Softcard admin password",
                                      "Link to choose a new admin password ('Forgot password' on the admin login)."),
    "admin_password_changed": EmailType("Your Softcard admin password was changed",
                                        "Security notice after an admin password change or reset."),
    "admin_email_confirm": EmailType("Confirm your new Softcard admin email",
                                     "Link sent to the new address when an admin changes their email."),
    "admin_email_changed": EmailType("Your Softcard admin email was changed",
                                     "Security notice sent to the old address after an admin email change."),
}


class Mailer:
    def __init__(self, config: Dict[str, Any]):
        self.host = config.get("SMTP_HOST", "")
        self.port = int(config.get("SMTP_PORT") or 587)
        self.user = config.get("SMTP_USER", "")
        self.password = config.get("SMTP_PASS", "")
        name, address = parseaddr(config.get("MAIL_FROM") or "")
        self.sender = formataddr((name or "Softcard", address or self.user or "no-reply@localhost"))
        self.reply_to = config.get("SUPPORT_EMAIL", "")
        self.outbox: List[EmailMessage] = []

    @property
    def enabled(self) -> bool:
        return bool(self.host)

    def build(self, to: str, kind: str, values: Dict[str, Any]) -> EmailMessage:
        spec = EMAILS[kind]
        values = dict(values, kind=kind, to=to)
        msg = EmailMessage()
        msg["Subject"] = spec.subject.format(**values)
        msg["From"] = self.sender
        msg["To"] = to
        if self.reply_to:
            msg["Reply-To"] = self.reply_to
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid(domain=parseaddr(self.sender)[1].partition("@")[2] or "localhost")
        msg["Auto-Submitted"] = "auto-generated"
        msg.set_content(render_template("email/%s.txt" % kind, **values))
        msg.add_alternative(render_template("email/%s.html" % kind, **values), subtype="html")
        return msg

    def deliver(self, msg: EmailMessage) -> None:
        context = ssl.create_default_context()
        if self.port == 465:
            with smtplib.SMTP_SSL(self.host, self.port, timeout=20, context=context) as smtp:
                self._login_and_send(smtp, msg)
        else:
            with smtplib.SMTP(self.host, self.port, timeout=20) as smtp:
                smtp.ehlo()
                if smtp.has_extn("starttls"):
                    smtp.starttls(context=context)
                    smtp.ehlo()
                self._login_and_send(smtp, msg)

    def _login_and_send(self, smtp: smtplib.SMTP, msg: EmailMessage) -> None:
        if self.user:
            smtp.login(self.user, self.password)
        smtp.send_message(msg)

    def send(self, to: str, kind: str, **values: Any) -> bool:
        """Render and send one message. Returns False (and logs) if it could not be sent."""
        msg = self.build(to, kind, values)
        if not self.enabled:
            self.outbox.append(msg)
            del self.outbox[:-50]
            log.info("SMTP_HOST is not set, so this %s email was not sent:\nTo: %s\nSubject: %s\n\n%s",
                     kind, to, msg["Subject"], msg.get_body(("plain",)).get_content())
            return True
        try:
            self.deliver(msg)
            log.info("sent %s email", kind)
            return True
        except (OSError, smtplib.SMTPException) as exc:
            log.error("could not send %s email: %s", kind, exc)
            return False


def send_email(to: str, kind: str, **values: Any) -> bool:
    """Send a message with the app's mailer (see EMAILS for the types)."""
    mailer: Mailer = current_app.extensions["softcard.mailer"]
    base = current_app.config["PUBLIC_BASE_URL"] or (request.host_url if has_request_context() else "")
    values.setdefault("base_url", base.rstrip("/"))
    values.setdefault("support_email", current_app.config["SUPPORT_EMAIL"])
    return mailer.send(to, kind, **values)
