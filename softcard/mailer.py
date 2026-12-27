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
from contextlib import contextmanager
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr
from typing import Any, Dict, Iterator, List, Tuple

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
    "two_factor": EmailType("Two-step sign-in on your Softcard account",
                            "Security notice: 2FA switched on or off, new recovery codes, or a recovery code used."),
    # Written in the admin panel for all users (see mailings.py).
    "notice": EmailType("{subject}", "Important notice to every user: privacy policy, terms, refunds, prices."),
    "news": EmailType("{subject}", "New features, for users who switched these emails on."),
    "contact_received": EmailType("{name} shared their details with you on Softcard",
                                  "To the owner of a profile, when a visitor used 'Share your details'."),
    "event_joined": EmailType("You're on the list: {title}",
                              "To a guest who joined an event: the details, their event card, a calendar file and a 'Can't come' link."),
    "event_guest": EmailType("{name} is coming to {title}",
                             "To the owner of an event when somebody joins (the owner can switch it off)."),
    "job_apply": EmailType("Confirm your application: {title}",
                           "To a job applicant: the link that confirms the application and opens its tracking page."),
    "invitation_reply": EmailType("{name} replied to your invitation",
                                  "To the owner of an invitation when a guest replies (the owner can switch it off)."),
    # Admin panel accounts (separate from user accounts).
    "admin_password_reset": EmailType("Reset your Softcard admin password",
                                      "Link to choose a new admin password ('Forgot password' on the admin login)."),
    "admin_password_changed": EmailType("Your Softcard admin password was changed",
                                        "Security notice after an admin password change or reset."),
    "admin_email_confirm": EmailType("Confirm your new Softcard admin email",
                                     "Link sent to the new address when an admin changes their email."),
    "admin_email_changed": EmailType("Your Softcard admin email was changed",
                                     "Security notice sent to the old address after an admin email change."),
    "admin_two_factor": EmailType("Two-step sign-in on your Softcard admin account",
                                  "Security notice: admin 2FA switched on or off, reset, or a recovery code used."),
}


def _answer(code: int, text: Any) -> str:
    """What the mail server said, on one line."""
    text = text.decode("utf-8", "replace") if isinstance(text, bytes) else str(text)
    return ("%s %s" % (code, " ".join(text.split())))[:300]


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

    @contextmanager
    def _connect(self) -> Iterator[smtplib.SMTP]:
        """A connection to the mail server, logged in."""
        context = ssl.create_default_context()
        if self.port == 465:
            smtp = smtplib.SMTP_SSL(self.host, self.port, timeout=20, context=context)
        else:
            smtp = smtplib.SMTP(self.host, self.port, timeout=20)
        with smtp:
            if self.port != 465:
                smtp.ehlo()
                if smtp.has_extn("starttls"):
                    smtp.starttls(context=context)
                    smtp.ehlo()
            if self.user:
                smtp.login(self.user, self.password)
            yield smtp

    def deliver(self, msg: EmailMessage) -> None:
        with self._connect() as smtp:
            smtp.send_message(msg)

    def try_send(self, msg: EmailMessage) -> Tuple[str, str]:
        """Send once, and say exactly what happened: (result, the server's answer).

        sent      handed over (or kept in the outbox, without SMTP_HOST)
        failed    this address was refused for good
        refused   the email itself was refused, or a limit of the provider is reached
        later     nothing was sent, and the same may work later
        unsure    the connection broke while sending: it may have been sent"""
        if not self.enabled:
            self._keep(msg)
            return "sent", ""
        handed_over, result = False, ("unsure", "")
        try:
            with self._connect() as smtp:
                handed_over = True
                try:
                    smtp.send_message(msg)
                    result = ("sent", "")
                except smtplib.SMTPRecipientsRefused as exc:
                    code, text = next(iter(exc.recipients.values()))
                    result = ("later" if code < 500 else "failed", _answer(code, text))
                except smtplib.SMTPResponseException as exc:
                    result = ("later" if exc.smtp_code < 500 else "refused", _answer(exc.smtp_code, exc.smtp_error))
                except (OSError, smtplib.SMTPException) as exc:
                    result = ("unsure", str(exc) or type(exc).__name__)
        except (OSError, smtplib.SMTPException) as exc:      # also while saying goodbye, when the result is already known
            if not handed_over:
                result = ("later", str(exc) or type(exc).__name__)
        return result

    def _keep(self, msg: EmailMessage) -> None:
        self.outbox.append(msg)
        del self.outbox[:-50]
        log.info("SMTP_HOST is not set, so this email was not sent:\nTo: %s\nSubject: %s\n\n%s",
                 msg["To"], msg["Subject"], msg.get_body(("plain",)).get_content())

    def send(self, to: str, kind: str, **values: Any) -> bool:
        """Render and send one message. Returns False (and logs) if it could not be sent."""
        msg = self.build(to, kind, values)
        if not self.enabled:
            self._keep(msg)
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
