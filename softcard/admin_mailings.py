"""The Emails pages of the admin panel: write an email to all users, test it, send it.

  GET  /emails                    all emails, and the limit per day
  POST /emails                    a new draft {kind, subject}
  POST /emails/limit              {per_day}
  GET  /emails/<id>               the editor of a draft, or the progress of an email that was started
  POST /emails/<id>               {action: save | test | check, seen, subject, body}
  GET  /emails/<id>/send          the last look: who gets it and how long it takes
  POST /emails/<id>/send          {seen}: start
  POST /emails/<id>/state         {action: pause | continue | cancel | retry | delete}
  GET  /emails/<id>/view          the email as people see it, for the frame
  POST /emails/preview            the fields -> the same, while writing (fetch)

Managers only. See mailings.py for the rules and the sending.
"""

import logging
import math

from flask import abort, current_app, flash, make_response, redirect, render_template, request, url_for

from . import mailings, repo
from .validation import ValidationError

log = logging.getLogger(__name__)

FORM_MAX = 120 * 1024                   # BODY_MAX characters, with room for scripts that need 9 bytes each
UPLOAD_LIMITS = {"mailing_save": FORM_MAX, "mailing_preview": FORM_MAX}      # for admin.csrf_guard
EDITORS = ("mailing_page", "mailing_save", "mailing_send")                   # pages that fetch the preview
STATES = {                              # action: (when it is possible, what to say)
    "pause": (("sending",), "Stopped. Nobody else gets this email until you press Continue."),
    "continue": (("paused",), "The sending goes on."),
    "cancel": (("sending", "paused"), "Ended. The others won't get this email."),
    "retry": (("sending", "paused", "done"), "The refused addresses are tried once more."),
}


def register(app, db, manager_required, current_admin, site_url) -> None:

    def load(mailing_id: int, *status: str):
        row = repo.get_mailing(db, mailing_id)
        if not row:
            abort(404)
        if status and row["status"] not in status:
            flash("This email has changed in the meantime. This is how it stands now.", "error")
            abort(redirect(url_for("mailing_page", mailing_id=mailing_id)))
        return row

    def mailer():
        return current_app.extensions["softcard.mailer"]

    def duration(people: int) -> str:
        """How long the sending takes, in words."""
        per_day = repo.mailing_limit(db)
        if people > per_day:
            return "about %d days (%d a day)" % (math.ceil(people / per_day), per_day)
        minutes = math.ceil(people * mailings.PACE / 60)
        return "about %d minute%s" % (minutes, "" if minutes == 1 else "s") if minutes < 90 else "about %d hours" % round(minutes / 60)

    def editor_page(row, form=None, error="", field="", seen=None):
        return render_template("admin/mailing.html", row=row, form=form or row, error=error, field=field, limits=mailings,
                               kind=mailings.KINDS[row["kind"]], seen=seen or row["saved_at"].isoformat(), site=site_url(),
                               people=repo.count_mailing_audience(db, row["kind"]), smtp=mailer().enabled)

    @app.get("/emails")
    @manager_required
    def mailing_list():
        return render_template("admin/mailings.html", rows=repo.list_mailings(db), kinds=mailings.KINDS, limits=mailings,
                               per_day=repo.mailing_limit(db), last_day=repo.mailing_last_day(db), smtp=mailer().enabled,
                               audience={k: repo.count_mailing_audience(db, k) for k in mailings.KINDS})

    @app.post("/emails")
    @manager_required
    def mailing_new():
        kind = request.form.get("kind", "")
        try:
            if kind not in mailings.KINDS:
                raise ValidationError("Choose what the email is about.", "kind")
            subject = mailings.validate({"subject": request.form.get("subject")}, False)["subject"]
        except ValidationError as exc:
            flash(exc.message, "error")
            return redirect(url_for("mailing_list"))
        return redirect(url_for("mailing_page", mailing_id=repo.create_mailing(db, kind, subject)))

    @app.post("/emails/limit")
    @manager_required
    def mailing_set_limit():
        value = request.form.get("per_day", "").strip()
        if not value.isdecimal() or len(value) > 9 or not 1 <= int(value) <= mailings.PER_DAY_MAX:
            flash("Enter a number from 1 to %d." % mailings.PER_DAY_MAX, "error")
        else:
            repo.set_mailing_limit(db, int(value))
            log.info("admin %s set the limit of emails to %d a day", current_admin()["id"], int(value))
            flash("Saved: at most %d emails in 24 hours." % int(value), "ok")
        return redirect(url_for("mailing_list"))

    @app.get("/emails/<int:mailing_id>")
    @manager_required
    def mailing_page(mailing_id: int):
        row = load(mailing_id)
        if row["status"] == "draft":
            return editor_page(row)
        counts, per_day = repo.mailing_counts(db, mailing_id), repo.mailing_limit(db)
        return render_template("admin/mailing_progress.html", row=row, kind=mailings.KINDS[row["kind"]], counts=counts,
                               total=sum(counts.values()), duration=duration(counts["waiting"]), per_day=per_day,
                               limit_reached=repo.mailing_last_day(db) >= per_day)

    @app.post("/emails/<int:mailing_id>")
    @manager_required
    def mailing_save(mailing_id: int):
        row, action, seen = load(mailing_id, "draft"), request.form.get("action"), request.form.get("seen", "")
        fields = {k: request.form.get(k, "") for k in ("subject", "body")}
        try:
            content = mailings.validate(fields, action in ("test", "check"))
        except ValidationError as exc:
            return editor_page(row, fields, exc.message, exc.field or "", seen), 400
        if not repo.save_mailing(db, mailing_id, content["subject"], content["body"], seen):
            return editor_page(row, content, "Somebody else saved this email after you opened it. Your text is below and isn't "
                               "saved. Copy what you need, and open the email again in a new tab to compare.", "", seen), 409
        if action == "check":
            return redirect(url_for("mailing_send", mailing_id=mailing_id))
        if action == "test":
            send_test(dict(row, **content))
        else:
            flash("Draft saved.", "ok")
        return redirect(url_for("mailing_page", mailing_id=mailing_id))

    def send_test(row) -> None:
        to = current_admin()["email"]
        msg = mailings.message(mailer(), row, to, site_url(), "test")
        msg.replace_header("Subject", "[Test] " + row["subject"])
        result, detail = mailer().try_send(msg)
        if result != "sent":
            log.warning("the test of mailing %s failed: %s %s", row["id"], result, detail)
            flash("The draft is saved, but the test email could not be sent: " + detail, "error")
            return
        repo.mailing_tested(db, row["id"])
        if mailer().enabled:
            flash("Draft saved. The test email is on its way to %s. Look at it on a phone too." % to, "ok")
        else:
            flash("Draft saved. SMTP_HOST isn't set here, so the test email was only written to the log.", "ok")

    @app.get("/emails/<int:mailing_id>/send")
    @manager_required
    def mailing_send(mailing_id: int):
        row = load(mailing_id, "draft")
        try:
            mailings.validate(row, True)
        except ValidationError as exc:
            return editor_page(row, None, exc.message, exc.field or ""), 400
        people = repo.count_mailing_audience(db, row["kind"])
        return render_template("admin/mailing_send.html", row=row, kind=mailings.KINDS[row["kind"]], people=people,
                               duration=duration(people), tested=bool(row["tested_at"] and row["tested_at"] >= row["saved_at"]),
                               smtp=mailer().enabled)

    @app.post("/emails/<int:mailing_id>/send")
    @manager_required
    def mailing_start(mailing_id: int):
        load(mailing_id, "draft")
        people = repo.start_mailing(db, mailing_id, request.form.get("seen", ""), current_admin()["id"], site_url())
        if people is None:
            flash("The email was changed in the meantime. Check it again before you send it.", "error")
        elif not people:
            flash("Nobody would get this email yet, so it wasn't started.", "error")
        else:
            log.warning("admin %s started mailing %s to %d users", current_admin()["id"], mailing_id, people)
            flash("Started. You can close this page: the sending goes on by itself.", "ok")
        return redirect(url_for("mailing_page", mailing_id=mailing_id))

    @app.post("/emails/<int:mailing_id>/state")
    @manager_required
    def mailing_state(mailing_id: int):
        action = request.form.get("action")
        if action == "delete":
            load(mailing_id, "draft")
            repo.delete_mailing_draft(db, mailing_id)
            flash("Draft deleted.", "ok")
            return redirect(url_for("mailing_list"))
        if action not in STATES:
            abort(400)
        load(mailing_id, *STATES[action][0])
        repo.change_mailing(db, mailing_id, action)
        log.warning("admin %s: %s mailing %s", current_admin()["id"], action, mailing_id)
        flash(STATES[action][1], "ok")
        return redirect(url_for("mailing_page", mailing_id=mailing_id))

    # ------------------------------------------------------------- preview

    def as_email(row):
        """The email in its frame: inline styles as in an email, but no scripts and no forms."""
        site = site_url()
        resp = make_response(render_template("email/%s.html" % row["kind"], kind=row["kind"],
                                             **mailings.values(row, site, "name@example.com", "example")))
        resp.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; img-src %s; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'self'; sandbox allow-same-origin" % site)
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        return resp

    @app.get("/emails/<int:mailing_id>/view")
    @manager_required
    def mailing_view(mailing_id: int):
        return as_email(load(mailing_id))

    @app.post("/emails/preview")
    @manager_required
    def mailing_preview():
        return as_email({"kind": "news" if request.form.get("kind") == "news" else "notice", "subject": request.form.get("subject", ""),
                         "body": request.form.get("body", "")[:mailings.BODY_MAX]})
