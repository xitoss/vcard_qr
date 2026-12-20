"""Cache-Control rules shared by the site and the admin panel (docs/cloudflare-setup.md).

- /assets/<file>?v=<hash>: the address changes whenever the file changes, so
  browsers and Cloudflare may keep a copy for a year.
- Pages that need a login, the API and the admin panel: "private, no-store".
- Any response that sets a cookie: "private, no-store", so a shared cache
  (Cloudflare) can never hand one person's cookie to somebody else.
- Public files (assets, photos, logos) never carry the session cookie at all.
  A signed-in visitor's session is refreshed by the next page instead.
- Every other page: "private, no-cache" unless the view chose something else.
  Profiles are not cached at the edge on purpose: each visit is counted, and an
  edit must show at once.
"""

from flask import Response, request
from flask.sessions import SecureCookieSessionInterface

LONG = "public, max-age=31536000, immutable"
PRIVATE = "private, no-store"
PAGE = "private, no-cache"


def cache_headers(resp: Response) -> Response:
    """after_request: long caching for versioned assets, a safe default for pages."""
    if request.path.startswith("/assets/") and request.args.get("v") and resp.status_code in (200, 304):
        resp.headers["Cache-Control"] = LONG
    elif resp.mimetype == "text/html" and "Cache-Control" not in resp.headers:
        resp.headers["Cache-Control"] = PAGE
    return resp


class SessionInterface(SecureCookieSessionInterface):
    """The normal signed-cookie session, with the two cookie rules above."""

    def save_session(self, app, session, response):
        if response.cache_control.public and not session.modified:
            return                          # a shared copy must not refresh, or carry, anyone's session
        super().save_session(app, session, response)
        if "Set-Cookie" in response.headers:
            response.headers["Cache-Control"] = PRIVATE
