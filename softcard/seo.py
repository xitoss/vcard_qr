"""Pages that should be found by search engines, and what tells them so.

  GET /qr, /qr/<type>   static QR code generator; each type has its own page and text (qr_types.py)
  GET /guides, /guides/<slug>  articles (guides.py, templates/guides/)
  GET /robots.txt       what may be visited
  GET /sitemap.xml      the public pages, and the profiles whose owner switched on "Show in search engines"

base.html asks public_page() about every page: a public one gets its address
and a link preview, all others ask not to be listed. /p/ is allowed in
robots.txt, because a profile's "noindex" can only be followed by a search
engine that may read the page. It also lets chat apps show a preview.
"""

from typing import Any, Dict

from flask import Blueprint, Response, abort, redirect, render_template, request
from markupsafe import escape

from . import repo
from .auth import db
from .guides import GUIDES, GUIDES_BY_SLUG
from .profiles import base_url
from .qr_types import BY_SLUG, OVERVIEW, QR_TYPES

bp = Blueprint("seo", __name__)

SITEMAP_PAGES = (("/", "/qr") + tuple("/qr/" + t["slug"] for t in QR_TYPES) + ("/guides",)
                 + tuple("/guides/" + g["slug"] for g in GUIDES) + ("/sponsor", "/privacy", "/terms", "/refunds"))
PUBLIC_PAGES = frozenset(SITEMAP_PAGES + ("/login", "/register"))
SITEMAP_PROFILES = 45_000          # a sitemap may hold 50,000 addresses
PRIVATE = ("/c/", "/dashboard", "/account", "/checkout", "/api/", "/auth/")


def public_page() -> Dict[str, Any]:
    """The address and preview picture of the page that is shown, or {} if it shouldn't be listed."""
    if request.path not in PUBLIC_PAGES:
        return {}
    guide = GUIDES_BY_SLUG.get(request.path.rsplit("/", 1)[1]) if request.path.startswith("/guides/") else None
    picture = guide["picture"] if guide else "qr" if request.path.startswith("/qr") else "home"
    return {"url": base_url() + request.path, "image": "%s/assets/images/previews/%s.jpg" % (base_url(), picture)}


def _static_qr(page: Dict[str, Any]) -> str:
    return render_template("static_qr.html", page=page, types=QR_TYPES, titles={t["key"]: t["form"] for t in QR_TYPES})


@bp.get("/qr")
def static_qr():
    return _static_qr(OVERVIEW)


@bp.get("/qr/<slug>")
def static_qr_type(slug: str):
    if slug not in BY_SLUG:
        abort(404)
    return _static_qr(BY_SLUG[slug])


@bp.get("/guides")
def guides():
    return render_template("guides/index.html", guides=GUIDES)


@bp.get("/guides/<slug>")
def guide(slug: str):
    g = GUIDES_BY_SLUG.get(slug) or abort(404)
    softcard = {"@type": "Organization", "name": "Softcard", "url": base_url() + "/"}
    data = {"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "description": g["description"],
            "image": public_page()["image"], "mainEntityOfPage": base_url() + request.path, "author": softcard, "publisher": softcard,
            "datePublished": g["published"].isoformat(), "dateModified": g["updated"].isoformat()}
    return render_template("guides/%s.html" % slug, guide=g, data=data, others=[o for o in GUIDES if o is not g])


@bp.get("/vcard")
def quick_vcard():                       # old address of the vCard tool
    return redirect("/qr/vcard", code=301)


@bp.get("/robots.txt")
def robots():
    lines = ["User-agent: *"] + ["Disallow: " + p for p in PRIVATE] + ["", "Sitemap: %s/sitemap.xml" % base_url(), ""]
    return Response("\n".join(lines), mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    entries = ["<url><loc>%s</loc></url>" % escape(base_url() + p) for p in SITEMAP_PAGES]
    for row in repo.listed_profiles(db(), SITEMAP_PROFILES):
        entries.append("<url><loc>%s/p/%s</loc><lastmod>%s</lastmod></url>"
                       % (escape(base_url()), row["name"], row["updated_at"].date().isoformat()))
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n'
            % "\n".join(entries))
    resp = Response(body, mimetype="application/xml")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp
