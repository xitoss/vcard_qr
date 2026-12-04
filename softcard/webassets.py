"""Static asset URLs with content fingerprints, shared by the site and the admin panel."""

import hashlib
import os
from typing import Callable, Dict

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(HERE, "web", "assets")


def asset_url_builder(fallback_version: str) -> Callable[[str], str]:
    """Return asset(path) -> "/assets/<path>?v=<hash of the file>".

    Any change to a file changes its URL, so browsers never keep a stale
    CSS/JS copy after an update.
    """
    fingerprints: Dict[str, str] = {}

    def asset(path: str) -> str:
        if path not in fingerprints:
            try:
                with open(os.path.join(ASSETS_DIR, path), "rb") as handle:
                    fingerprints[path] = hashlib.sha256(handle.read()).hexdigest()[:12]
            except OSError:
                fingerprints[path] = fallback_version
        return "/assets/%s?v=%s" % (path, fingerprints[path])

    return asset
