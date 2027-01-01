"""Pages that should be found by search engines, and what tells them so.

  GET /qr, /qr/<type>   static QR code generator; each type has its own page and text (qr_types.py)
  GET /robots.txt       what may be visited
  GET /sitemap.xml      the public pages, the articles, and the profiles whose owner switched on "Show in search engines"

base.html asks public_page() about every page: a public one gets its address
and a link preview, all others ask not to be listed. A page with its own
preview sets g.public_page (articles.py). /p/ is allowed in
robots.txt, because a profile's "noindex" can only be followed by a search
engine that may read the page. It also lets chat apps show a preview.
"""

from typing import Any, Dict

from flask import Blueprint, Response, abort, current_app, g, redirect, render_template, request
from markupsafe import escape

from . import ads, repo
from .auth import db
from .profiles import base_url
from .qr_types import BY_SLUG, OVERVIEW, QR_TYPES

bp = Blueprint("seo", __name__)

SITEMAP_PAGES = ("/", "/qr") + tuple("/qr/" + t["slug"] for t in QR_TYPES) + ("/sponsor", "/privacy", "/terms", "/refunds")
PUBLIC_PAGES = frozenset(SITEMAP_PAGES + ("/login", "/register"))
SITEMAP_PROFILES = 45_000          # a sitemap may hold 50,000 addresses
PRIVATE = ("/c/", "/dashboard", "/account", "/checkout", "/api/", "/auth/", "/track/")


def public_page() -> Dict[str, Any]:
    """The address and preview picture of the page that is shown, or {} if it shouldn't be listed."""
    if "public_page" in g:
        return g.public_page
    if request.path not in PUBLIC_PAGES:
        return {}
    picture = "qr" if request.path.startswith("/qr") else "home"
    # The asset address carries the version, so chat apps fetch a new picture after a release.
    image = current_app.extensions["softcard.asset"]("images/previews/%s.jpg" % picture)
    return {"url": base_url() + request.path, "image": base_url() + image}


def _static_qr(page: Dict[str, Any]) -> str:
    ad = ads.banner("qr") if page["key"] not in ads.NO_ADS else ""
    on = bool(ads.units_for_page("qr"))
    return render_template("static_qr.html", page=page, ad=ad, ad_types={t["key"] for t in QR_TYPES if on and t["key"] not in ads.NO_ADS}, types=QR_TYPES, articles=repo.live_articles(db(), 3),
                           titles={t["key"]: t["form"] for t in QR_TYPES})


@bp.get("/qr")
def static_qr():
    return _static_qr(OVERVIEW)


@bp.get("/qr/<slug>")
def static_qr_type(slug: str):
    if slug not in BY_SLUG:
        abort(404)
    return _static_qr(BY_SLUG[slug])


@bp.get("/vcard")
def quick_vcard():                       # old address of the vCard tool
    return redirect("/qr/vcard", code=301)


@bp.get("/robots.txt")
def robots():
    lines = ["User-agent: *"] + ["Disallow: " + p for p in PRIVATE] + ["", "Sitemap: %s/sitemap.xml" % base_url(),
                                                                     "Sitemap: %s/sitemap-jobs.xml" % base_url(), ""]
    return Response("\n".join(lines), mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    entries = ["<url><loc>%s</loc></url>" % escape(base_url() + p) for p in SITEMAP_PAGES]
    articles = repo.live_articles(db())
    if articles:
        entries.append("<url><loc>%s/articles</loc></url>" % escape(base_url()))
    for row in articles:
        entries.append("<url><loc>%s/articles/%s</loc><lastmod>%s</lastmod></url>"
                       % (escape(base_url()), row["slug"], row["updated_at"].date().isoformat()))
    for row in repo.listed_profiles(db(), SITEMAP_PROFILES):
        entries.append("<url><loc>%s/p/%s</loc><lastmod>%s</lastmod></url>"
                       % (escape(base_url()), row["name"], row["updated_at"].date().isoformat()))
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n'
            % "\n".join(entries))
    resp = Response(body, mimetype="application/xml")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp
