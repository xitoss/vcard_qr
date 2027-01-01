"""Articles: written in the admin panel (admin_articles.py), read by visitors.

  GET /articles                       all published articles
  GET /articles/<slug>                one article; its earlier addresses lead to it
  GET /articles/media/<name>.webp     a picture in an article
  GET /articles/media/<name>.jpg      the same one for link previews and the overview (1200 x 630)

The text is Markdown. Raw HTML in it is shown as text, links can't run
scripts, and pictures only come from this site, so nothing an admin types can
harm a visitor.
"""

import functools
import io
import re
import secrets
from typing import Any, Dict, List, Tuple
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, current_app, g, redirect, render_template
from markdown_it import MarkdownIt
from markupsafe import Markup, escape
from PIL import Image, ImageOps

from . import ads, repo
from .auth import db
from .photo import LOGO_FORMATS, MAX_LOGO_SOURCE_PIXELS
from .profiles import base_url
from .validation import ValidationError, check_text, normalize_text

bp = Blueprint("articles", __name__)

TITLE_MAX, SLUG_MAX, DESCRIPTION_MAX, BODY_MAX = 110, 80, 200, 40_000
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
IMAGE_RE = re.compile(r"^[a-z0-9]{12}-([0-9]{1,4})x([0-9]{1,4})$")
MEDIA_RE = re.compile(r"^/articles/media/[a-z0-9]{12}-([0-9]{1,4})x([0-9]{1,4})\.webp$")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
IMAGE_WIDTH = 1600
PREVIEW_SIZE = (1200, 630)
WORDS_PER_MINUTE = 220
AD_WORDS = 200                   # at least this much text for each ad
AD_INDEX = 3                     # the list of articles has an ad from this many articles on


# ---------------------------------------------------------------- Markdown

def _local(src: str) -> bool:
    return src.startswith("/") and not src.startswith(("//", "/\\"))


def _adapt(state) -> None:
    """Headings below the page's own one, pictures as figures, no inline styles (the CSP blocks them)."""
    tokens = state.tokens
    for i, t in enumerate(tokens):
        if t.type in ("heading_open", "heading_close"):
            t.tag = "h%d" % min(max(int(t.tag[1]), 2), 4)
        elif t.type in ("th_open", "td_open") and t.attrGet("style"):
            t.attrs = {"class": "al-" + str(t.attrGet("style")).rsplit(":", 1)[1]}
        elif t.type == "inline" and t.children:
            if len(t.children) == 1 and t.children[0].type == "image" and tokens[i - 1].type == "paragraph_open":
                for p in (tokens[i - 1], tokens[i + 1]):
                    p.tag, p.hidden = "figure", False
            for c in t.children:
                if c.type == "link_open" and urlsplit(str(c.attrGet("href"))).scheme in ("http", "https"):
                    c.attrs.update(target="_blank", rel="noopener")


def _image(self, tokens, idx, options, env) -> str:
    t = tokens[idx]
    src = str(t.attrGet("src") or "")
    if not _local(src):
        return ""
    known = MEDIA_RE.match(src)
    size = ' width="%s" height="%s"' % known.groups() if known else ""
    html = '<img src="%s" alt="%s"%s loading="lazy">' % (
        escape(src), escape(self.renderInlineAsText(t.children or [], options, env)), size)
    caption = t.attrGet("title")
    return html + ("<figcaption>%s</figcaption>" % escape(caption) if caption and len(tokens) == 1 else "")


def _markdown() -> MarkdownIt:
    md = MarkdownIt("js-default", {"html": False, "breaks": True}).disable("code")     # four spaces are no code block
    md.core.ruler.push("softcard", _adapt)
    md.add_render_rule("image", _image)
    md.add_render_rule("table_open", lambda self, *a: '<div class="article-table"><table>\n')
    md.add_render_rule("table_close", lambda self, *a: "</table></div>\n")
    return md


MD = _markdown()


@functools.lru_cache(maxsize=64)
def render_body(body: str) -> Markup:
    return Markup(MD.render(body))


@functools.lru_cache(maxsize=64)
def _parts(body: str) -> List[Tuple[int, str]]:
    """The text, cut before its headings, as (words, HTML)."""
    env: Dict[str, Any] = {}
    tokens = MD.parse(body, env)
    cuts = [i for i, t in enumerate(tokens) if i and t.type == "heading_open" and t.level == 0
            and tokens[i - 1].type != "heading_close"]
    parts = []
    for start, end in zip([0] + cuts, cuts + [len(tokens)]):
        words = sum(len(t.content.split()) for t in tokens[start:end])
        parts.append((words, MD.renderer.render(tokens[start:end], MD.options, env)))
    return parts


def body_with_ads(body: str, units: Dict[str, Markup]) -> Markup:
    """The article with its ads: before headings, and only as many as the length
    can carry. Short articles get none, because Google wants more text than ads."""
    parts = _parts(body)
    total = sum(words for words, _ in parts)
    if total < AD_WORDS:
        return render_body(body)
    places, before, top = {}, 0, 0
    middle = None
    for i, (words, _) in enumerate(parts[:-1], 1):
        before += words
        if total - before < AD_WORDS:
            break
        if not top and before >= AD_WORDS // 2:
            top, places[i] = before, "article_top"
        elif top and before - top >= AD_WORDS:
            distance = abs(before - (top + total) / 2)
            if middle is None or distance < middle[0]:
                middle = (distance, i)
    if middle:
        places[middle[1]] = "article_middle"
    html = []
    for i, (_, part) in enumerate(parts):
        html += [units.get(places.get(i, ""), ""), part]
    return Markup("".join(html + [units.get("article_end", "")]))


def minutes(body: str) -> int:
    return max(1, round(len(body.split()) / WORDS_PER_MINUTE))


# -------------------------------------------------------------- validation

def suggest_slug(title: str) -> str:
    """'How big should it be?' -> 'how-big-should-it-be' ('article' if there are no Latin letters)."""
    words = re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", title.lower())).strip("-")
    while len(words) > 60 and "-" in words:
        words = words.rsplit("-", 1)[0]
    return "article" if words in ("", "media") else words[:60]


def validate_title(value: Any) -> str:
    return check_text("title", "The title", normalize_text(value), TITLE_MAX, True)


def validate_article(form: Dict[str, Any], publish: bool) -> Dict[str, str]:
    """The fields of the editor, cleaned. A draft may be unfinished, a published article may not."""
    title = validate_title(form.get("title"))
    slug = normalize_text(form.get("slug")).lower()
    if not SLUG_RE.match(slug) or len(slug) > SLUG_MAX or slug == "media":
        raise ValidationError("For the address, use the letters a to z, numbers, and single hyphens between them, at most %d characters."
                              % SLUG_MAX, "slug")
    description = check_text("description", "The short description", normalize_text(form.get("description")), DESCRIPTION_MAX, publish)
    body = CONTROL_RE.sub("", str(form.get("body") or "").replace("\r\n", "\n").replace("\r", "\n")).strip()
    if len(body) > BODY_MAX:
        raise ValidationError("The text is too long: %d of at most %d characters. Make two articles of it." % (len(body), BODY_MAX), "body")
    if publish and not body:
        raise ValidationError("Write the text before you publish.", "body")
    for t in MD.parse(body):
        for c in t.children or []:
            if c.type == "image" and not _local(str(c.attrGet("src") or "")):
                raise ValidationError("Pictures from other websites can't be shown. Upload the picture instead of using %s"
                                      % str(c.attrGet("src"))[:80], "body")
    cover = str(form.get("cover") or "")
    return {"title": title, "slug": slug, "description": description, "body": body, "cover": cover if IMAGE_RE.match(cover) else ""}


def process_picture(raw: bytes) -> Tuple[str, bytes, bytes]:
    """An uploaded picture -> (name, WebP for the article, JPEG for previews). Drops the camera's location data."""
    try:
        with Image.open(io.BytesIO(raw), formats=LOGO_FORMATS) as img:
            if img.width * img.height > MAX_LOGO_SOURCE_PIXELS:
                raise ValidationError("The picture has too many pixels. Make it smaller first, for example 2000 pixels wide.")
            clean = ImageOps.exif_transpose(img).convert("RGBA")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("This file can't be read. Choose a PNG, JPG or WebP picture.")
    if min(clean.size) < 16:
        raise ValidationError("The picture is too small.")
    clean.thumbnail((IMAGE_WIDTH, IMAGE_WIDTH * 2), Image.Resampling.LANCZOS)
    if clean.getchannel("A").getextrema() == (255, 255):
        clean = clean.convert("RGB")
    clean.info.clear()
    webp, jpeg = io.BytesIO(), io.BytesIO()
    clean.save(webp, "WEBP", quality=82, method=4)
    flat = Image.new("RGB", clean.size, "white")
    flat.paste(clean, mask=clean if clean.mode == "RGBA" else None)
    ImageOps.fit(flat, PREVIEW_SIZE, Image.Resampling.LANCZOS).save(jpeg, "JPEG", quality=84, optimize=True, progressive=True)
    letters = "abcdefghijklmnopqrstuvwxyz0123456789"
    name = "%s-%dx%d" % ("".join(secrets.choice(letters) for _ in range(12)), *clean.size)
    return name, webp.getvalue(), jpeg.getvalue()


def picture_response(database, filename: str, cache: str) -> Response:
    name, _, kind = filename.rpartition(".")
    row = repo.article_image(database, name) if IMAGE_RE.match(name) and kind in ("webp", "jpg") else None
    if not row:
        abort(404)
    resp = Response(bytes(row["image" if kind == "webp" else "preview"]), mimetype="image/webp" if kind == "webp" else "image/jpeg")
    resp.headers["Cache-Control"] = cache
    return resp


# ------------------------------------------------------------------- pages

def view(content: Dict[str, str], updated=None) -> Dict[str, Any]:
    """What _article.html shows, for visitors and for the preview in the admin panel."""
    cover = IMAGE_RE.match(content["cover"])
    return dict(content, html=render_body(content["body"]), minutes=minutes(content["body"]), updated=updated,
                cover_size=cover.groups() if cover else None)


def preview_picture(content: Dict[str, str]) -> str:
    if content["cover"]:
        return "/articles/media/%s.jpg" % content["cover"]
    return current_app.extensions["softcard.asset"]("images/previews/%s.jpg" % ("qr" if "qr" in content["slug"].split("-") else "home"))


@bp.get("/articles")
def index():
    rows = repo.live_articles(db())
    if rows:
        g.public_page = {"url": base_url() + "/articles", "image": base_url() + current_app.extensions["softcard.asset"]("images/previews/home.jpg")}
    return render_template("articles/index.html", ad=ads.banner("index") if len(rows) >= AD_INDEX else "",
                           articles=[dict(r["live"], slug=r["slug"], minutes=minutes(r["live"]["body"])) for r in rows])


@bp.get("/articles/<slug>")
def article(slug: str):
    row = repo.live_article(db(), slug.lower()) if len(slug) <= SLUG_MAX else None
    if not row:
        abort(404)
    if slug != row["slug"]:                                            # an earlier address
        resp = redirect("/articles/" + row["slug"], code=301)
        resp.headers["Cache-Control"] = "no-cache"
        return resp
    live = row["live"]
    page = {"url": "%s/articles/%s" % (base_url(), slug), "image": base_url() + preview_picture(live)}
    g.public_page = page
    softcard = {"@type": "Organization", "name": "Softcard", "url": base_url() + "/"}
    data = {"@context": "https://schema.org", "@type": "Article", "headline": live["title"], "description": live["description"],
            "image": page["image"], "mainEntityOfPage": page["url"], "author": softcard, "publisher": softcard,
            "datePublished": row["published_at"].isoformat(), "dateModified": row["updated_at"].isoformat()}
    others = [r for r in repo.live_articles(db(), 6) if r["slug"] != slug][:5]
    shown = view(live, row["updated_at"])
    units = ads.units_for_page("article_top", "article_middle", "article_end")
    if units:
        shown["html"] = body_with_ads(live["body"], units)
        if "adsbygoogle" in shown["html"]:
            ads.use()
    return render_template("articles/article.html", article=shown, data=data, others=others)


@bp.get("/articles/media/<filename>")
def picture(filename: str):
    return picture_response(db(), filename, "public, max-age=31536000, immutable")
