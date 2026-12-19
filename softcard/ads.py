"""Ads from Google AdSense.

  GET /ads.txt      says that Google may sell ads on this site, once a publisher ID is saved

Managers set everything in the admin panel (Ads): the publisher ID, the ID of
an ad unit for each place, and the switch. As soon as the publisher ID is
saved, /ads.txt and a meta tag show Google who owns the site, which its review
needs; that loads nothing from Google. Only the switch brings the ads.

Articles have up to three ads. The list of articles, the home page and the
static QR pages have one at the bottom; on the last two it is a low banner, far
from the download buttons. Premium users see none. They are never on profiles,
on pages where people sign up, pay or manage something, or on the QR pages for
Wi-Fi and contacts (NO_ADS): an ad script could read what people type there.

A view asks units_for_page() which places it may fill. When the answer isn't
empty, base.html loads Google's script and security_headers() sends csp()
instead of the strict policy of all other pages.
"""

import re
import secrets
from typing import Any, Dict, Iterable

from flask import Blueprint, Response, abort, current_app, g
from markupsafe import Markup

from . import repo
from .auth import current_user
from .validation import ValidationError

bp = Blueprint("ads", __name__)

PLACES = {
    "article_top": ("Article, near the start", "After the first part."),
    "article_middle": ("Article, in the middle", "Only in articles that are long enough."),
    "article_end": ("Article, at the end", "Below the text."),
    "index": ("List of articles", "Below the list, from three articles."),
    "home": ("Home page, above the footer", "A low banner below everything else."),
    "qr": ("Static QR pages, at the bottom", "A low banner below the guide. Not on the pages for Wi-Fi and contacts."),
}
BANNERS = ("home", "qr")         # always a low banner; elsewhere Google picks the shape
NO_ADS = ("wifi", "vcard", "mecard")     # static QR types (qr_types.py)
NOTHING = {"on": False, "publisher": "", "units": {}}
PUBLISHER_RE = re.compile(r"(?<![0-9a-z])(?:ca-)?pub-([0-9]{16})(?![0-9])")
UNIT_RE = re.compile(r"^[0-9]{8,12}$")
SLOT_RE = re.compile(r"data-ad-slot=[\"']?([0-9]{8,12})(?![0-9])")
INPUT_MAX = 2000                 # room for a whole ad code
GOOGLE_ID = "f08c47fec0942fa0"   # Google's own ID in every ads.txt

# Google changes the domains of its ads, so it only supports a policy with a
# nonce: https://support.google.com/adsense/answer/16283098
CSP = ("object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
       "script-src 'nonce-%s' 'unsafe-inline' 'unsafe-eval' 'strict-dynamic' https: http:")
UNIT = Markup('<aside class="ad{2}" aria-label="Advertisement"><span class="ad-label">Advertisements</span>'
              '<ins class="adsbygoogle" data-ad-client="ca-{0}" data-ad-slot="{1}"{3}></ins></aside>\n')

ANY_SHAPE = Markup(' data-ad-format="auto" data-full-width-responsive="true"')


def settings() -> Dict[str, Any]:
    """The newest save, read once per request."""
    if "ad_settings" not in g:
        row = repo.ad_settings(current_app.extensions["softcard.db"])
        g.ad_settings = row["data"] if row else NOTHING
    return g.ad_settings


def units_for_page(*places: str) -> Dict[str, Markup]:
    """The ads for these places, as HTML; {} if they are off or the visitor has Premium."""
    s = settings()
    if not s["on"]:
        return {}
    user = current_user()
    if user and user["plan_info"]["premium"]:
        return {}
    return {p: UNIT.format(s["publisher"], s["units"][p], *((" ad-banner", "") if p in BANNERS else ("", ANY_SHAPE)))
            for p in places if s["units"].get(p)}


def banner(place: str) -> Markup:
    """The one ad of a page, which then loads Google's script; "" if there is none."""
    unit = units_for_page(place).get(place, Markup(""))
    if unit:
        use()
    return unit


def use() -> None:
    """This page shows ads: load Google's script, with the policy it needs."""
    g.ad_nonce = secrets.token_urlsafe(16)


def nonce() -> str:
    """The nonce of a page with ads, "" on all others."""
    return g.get("ad_nonce", "")


def script_nonce() -> Markup:
    """The attribute that every script tag needs on a page that can have ads."""
    return Markup(' nonce="{}"').format(nonce()) if nonce() else Markup("")


def csp() -> str:
    return CSP % nonce() if nonce() else ""


def validate(form: Dict[str, str]) -> Dict[str, Any]:
    """The form of the admin panel. Finds the IDs in pasted AdSense code too; nothing else of it is kept."""
    text = form.get("publisher", "").strip()
    found = set(PUBLISHER_RE.findall(text))
    if text and len(found) != 1:
        raise ValidationError("The publisher ID is pub- followed by 16 numbers. In AdSense, open Account, then Settings, "
                              "then Account information.", "publisher")
    units = {}
    for place, (name, _) in PLACES.items():
        value = form.get(place, "").strip()
        ids = set(SLOT_RE.findall(value)) or ({value} if UNIT_RE.match(value) else set())
        if value and len(ids) != 1:
            raise ValidationError("%s: enter the ad unit's ID, which is the number after data-ad-slot in its code." % name, place)
        if ids:
            units[place] = ids.pop()
    on = form.get("on") == "1"
    if (on or units) and not found:
        raise ValidationError("Enter the publisher ID first.", "publisher")
    if on and not units:
        raise ValidationError("Enter the ID of at least one ad unit before you switch the ads on.", next(iter(PLACES)))
    return {"on": on, "publisher": "pub-" + found.pop() if found else "", "units": units}


def names(places: Iterable[str]) -> str:
    return ", ".join(PLACES[p][0] for p in PLACES if p in places)


@bp.get("/ads.txt")
def ads_txt():
    if not settings()["publisher"]:
        abort(404)
    return Response("google.com, %s, DIRECT, %s\n" % (settings()["publisher"], GOOGLE_ID), mimetype="text/plain")
