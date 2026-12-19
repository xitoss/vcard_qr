"""The guides at /guides: articles about visiting cards and QR codes.

Each one is a template, templates/guides/<slug>.html; this list has what the
overview, the sitemap and search engines need. Newest first. Change "updated"
when the text really changes, not for a corrected comma.

picture    link preview: assets/images/previews/<picture>.jpg
"""

from datetime import date

GUIDES = (
    {
        "slug": "what-to-put-on-a-visiting-card",
        "title": "What to put on a visiting card",
        "description": "What belongs on a visiting card, what to leave out, and the sizes, margins and letter sizes that work in "
                       "print. With a checklist.",
        "published": date(2026, 12, 20), "updated": date(2026, 12, 20), "minutes": 4, "picture": "home",
    },
    {
        "slug": "qr-code-size-for-print",
        "title": "How big should a QR code be in print?",
        "description": "The right QR code size for cards, menus, posters and signs: two simple rules, a table by content, and the "
                       "mistakes that stop a code from scanning.",
        "published": date(2026, 12, 20), "updated": date(2026, 12, 20), "minutes": 3, "picture": "qr",
    },
    {
        "slug": "static-or-dynamic-qr-code",
        "title": "Static or dynamic QR code: which one do you need?",
        "description": "A static QR code can't be changed, a dynamic one depends on a service. What that means for cost, privacy and "
                       "printed codes, and how to choose.",
        "published": date(2026, 12, 20), "updated": date(2026, 12, 20), "minutes": 3, "picture": "qr",
    },
)

GUIDES_BY_SLUG = {g["slug"]: g for g in GUIDES}
