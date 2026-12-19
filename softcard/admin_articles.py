"""The Articles pages of the admin panel: write, preview, publish.

  GET  /articles                             all articles
  POST /articles                             a new draft {title}
  GET  /articles/<id>                        the editor (viewers see the preview only)
  POST /articles/<id>                        save {action: save | publish, small, seen, and the fields}
  POST /articles/<id>/state                  {action: unpublish | discard | delete}
  POST /articles/preview                     the fields -> the article's HTML, for the preview (fetch)
  POST /articles/<id>/pictures               upload a picture -> JSON (fetch)
  POST /articles/<id>/pictures/<name>/delete (fetch)
  GET  /articles/media/<name>.webp | .jpg    the pictures, at the same address as on the site

Visitors see the live version; saving only changes the draft. See articles.py
for the rules about the text. Writing needs the role editor.
"""

import logging
import re

from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from . import articles, repo
from .validation import ValidationError

log = logging.getLogger(__name__)

PICTURE_MAX = 12 * 1024 * 1024          # bytes of an uploaded picture (shrunk on the server)
FORM_MAX = 480 * 1024                   # BODY_MAX characters, with room for scripts that need 9 bytes each
FIELDS = ("title", "slug", "description", "body", "cover")
# The limits for admin.csrf_guard, which reads the form first.
UPLOAD_LIMITS = {"article_picture_add": PICTURE_MAX + 64 * 1024, "article_save": FORM_MAX, "article_preview": FORM_MAX}


def register(app, db, login_required, editor_required, current_admin, site_url) -> None:

    def load(article_id: int):
        row = repo.get_article(db, article_id)
        if not row:
            abort(404)
        return row

    def form_fields():
        fields = {k: request.form.get(k, "") for k in FIELDS}
        if not articles.IMAGE_RE.match(fields["cover"]):
            fields["cover"] = ""
        return fields

    def editor_page(row, form=None, error="", field="", seen=None):
        content = form or row["draft"]
        return render_template("admin/article.html", row=row, form=content, error=error, field=field, site=site_url(),
                               seen=seen or row["saved_at"].isoformat(), pictures=repo.article_images(db, row["id"]),
                               article=articles.view(content), changed=row["live"] != row["draft"], limits=articles,
                               picture_max=PICTURE_MAX)

    @app.get("/articles")
    @login_required
    def article_list():
        return render_template("admin/articles.html", rows=repo.list_articles(db), site=site_url(), title_max=articles.TITLE_MAX)

    @app.post("/articles")
    @editor_required
    def article_new():
        try:
            title = articles.validate_title(request.form.get("title"))
        except ValidationError as exc:
            flash(exc.message, "error")
            return redirect(url_for("article_list"))
        row = repo.create_article(db, title, articles.suggest_slug(title), current_admin()["id"])
        log.info("admin %s started article %s", current_admin()["id"], row["id"])
        return redirect(url_for("article_edit", article_id=row["id"]))

    @app.get("/articles/<int:article_id>")
    @login_required
    def article_edit(article_id: int):
        return editor_page(load(article_id))

    @app.post("/articles/<int:article_id>")
    @editor_required
    def article_save(article_id: int):
        row = load(article_id)
        publish = request.form.get("action") == "publish"
        seen = request.form.get("seen", "")
        try:
            content = articles.validate_article(form_fields(), publish)
        except ValidationError as exc:
            return editor_page(row, form_fields(), exc.message, exc.field or "", seen), 400
        result = repo.save_article(db, article_id, content, current_admin()["id"], seen, publish, request.form.get("small") == "1")
        if result == "missing":
            abort(404)
        if result == "taken":
            return editor_page(row, content, "Another article uses this address, or used it before. Choose another one.", "slug", seen), 409
        if result == "changed":
            return editor_page(row, content, "Somebody else saved this article after you opened it. Your text is below and isn't saved. "
                               "Copy what you need, and open the article again in a new tab to compare.", "", seen), 409
        log.info("admin %s %s article %s", current_admin()["id"], "published" if publish else "saved", article_id)
        if publish:
            flash("The article is online.", "ok")
            links = set(re.findall(r"\]\(/articles/([a-z0-9-]+)\)", content["body"]))
            missing = sorted(s for s in links if not repo.live_article(db, s))
            if missing:
                flash("It links to articles that aren't published: %s. Visitors see an error there until you publish them."
                      % ", ".join(missing), "error")
        else:
            flash("Draft saved." + (" Visitors still see the published version." if row["live"] else ""), "ok")
        return redirect(url_for("article_edit", article_id=article_id))

    @app.post("/articles/<int:article_id>/state")
    @editor_required
    def article_state(article_id: int):
        row, action = load(article_id), request.form.get("action")
        if action == "delete":
            repo.delete_article(db, article_id)
            flash("Article deleted.", "ok")
        elif action == "unpublish":
            repo.unpublish_article(db, article_id)
            flash("Visitors can't see the article any more. It is a draft again.", "ok")
        elif action == "discard" and row["live"]:
            repo.discard_article_draft(db, article_id, current_admin()["id"])
            flash("The draft is the same as the published version again.", "ok")
        else:
            abort(400)
        log.info("admin %s: %s article %s", current_admin()["id"], action, article_id)
        return redirect(url_for("article_list") if action == "delete" else url_for("article_edit", article_id=article_id))

    @app.post("/articles/preview")
    @editor_required
    def article_preview():
        return render_template("articles/_article.html", article=articles.view(form_fields()))

    @app.post("/articles/<int:article_id>/pictures")
    @editor_required
    def article_picture_add(article_id: int):
        load(article_id)
        upload = request.files.get("picture")
        if not upload:
            return jsonify(error="Choose a picture."), 400
        try:
            name, webp, jpeg = articles.process_picture(upload.read())
        except ValidationError as exc:
            return jsonify(error=exc.message), 400
        repo.add_article_image(db, article_id, name, webp, jpeg)
        return jsonify(name=name), 201

    @app.post("/articles/<int:article_id>/pictures/<name>/delete")
    @editor_required
    def article_picture_delete(article_id: int, name: str):
        live = load(article_id)["live"]
        if live and (name in live["body"] or name == live["cover"]):
            return jsonify(error="The published article uses this picture. Publish the article without it first."), 409
        repo.delete_article_image(db, article_id, name)
        return jsonify(deleted=True)

    @app.get("/articles/media/<filename>")
    @login_required
    def article_media(filename: str):
        return articles.picture_response(db, filename, "private, max-age=3600")
