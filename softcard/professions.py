"""Professions: a small line drawing in the header of a profile, and the themes that suit it.

The drawing is one inline SVG (viewBox 0 0 96 96, stroked with currentColor), shown faintly
in the theme's colours by profile.css. Each profession suggests three themes in the editor;
any theme can be used with any profession. "" means none, and is the default.
"""

from markupsafe import Markup

PROFESSIONS = {
    "business": {"name": "Business & corporate", "themes": ("navy", "charcoal", "slate"),
            "art": '<path d="M12 84V12M12 84h72"/><path d="M12 64h72M12 44h72M12 24h72" opacity=".4"/><path d="M20 72l16-16 12 8 18-24 14-12"/><path d="M68 26l12-6v12"/>'},
    "technology": {"name": "Technology & coding", "themes": ("slate", "teal", "indigo"),
            "art": '<path d="M32 28L12 48l20 20M64 28l20 20-20 20M55 18L41 78"/>'},
    "finance": {"name": "Finance & accounting", "themes": ("navy", "emerald", "amber"),
            "art": '<path d="M12 84h72"/><rect x="18" y="62" width="11" height="22" rx="2"/><rect x="36" y="50" width="11" height="34" rx="2"/><rect x="54" y="38" width="11" height="46" rx="2"/><rect x="72" y="26" width="11" height="58" rx="2"/><path d="M14 46l18-14 14 8 30-24M66 14h11v11"/>'},
    "legal": {"name": "Legal", "themes": ("burgundy", "navy", "slate"),
            "art": '<path d="M48 14v66M30 82h36M18 26h60M48 14l-6 12M48 14l6 12"/><path d="M18 26L8 52h20zM78 26L68 52h20z"/><path d="M8 52a10 7 0 0 0 20 0M68 52a10 7 0 0 0 20 0"/>'},
    "healthcare": {"name": "Healthcare & medical", "themes": ("clinic", "teal", "blue"),
            "art": '<path d="M6 52h20l7-16 11 34 10-46 9 28h27"/><path d="M76 16v16M68 24h16"/>'},
    "education": {"name": "Education & training", "themes": ("blue", "emerald", "stone"),
            "art": '<path d="M48 30c-10-8-24-10-36-8v52c12-2 26 0 36 8 10-8 24-10 36-8V22c-12-2-26 0-36 8zM48 30v52"/><path d="M20 36c8 0 14 2 20 5M20 48c8 0 14 2 20 5M56 41c6-3 12-5 20-5M56 53c6-3 12-5 20-5" opacity=".6"/>'},
    "engineering": {"name": "Engineering & construction", "themes": ("steel", "amber", "stone"),
            "art": '<path d="M73.5 43.1 L81.8 43.9 L81.8 52.1 L73.5 52.9 L69.5 62.6 L74.7 69.0 L69.0 74.7 L62.6 69.5 L52.9 73.5 L52.1 81.8 L43.9 81.8 L43.1 73.5 L33.4 69.5 L27.0 74.7 L21.3 69.0 L26.5 62.6 L22.5 52.9 L14.2 52.1 L14.2 43.9 L22.5 43.1 L26.5 33.4 L21.3 27.0 L27.0 21.3 L33.4 26.5 L43.1 22.5 L43.9 14.2 L52.1 14.2 L52.9 22.5 L62.6 26.5 L69.0 21.3 L74.7 27.0 L69.5 33.4Z"/><circle cx="48" cy="48" r="11"/>'},
    "realestate": {"name": "Real estate & property", "themes": ("navy", "amber", "espresso"),
            "art": '<path d="M6 84h84"/><path d="M14 84V52h16v32M30 84V32l10-8 10 8v52M50 84V46h14v38M64 84V20h20v64"/><path d="M70 30h8M70 42h8M70 54h8M36 42h8M36 54h8" opacity=".6"/>'},
    "sales": {"name": "Sales & marketing", "themes": ("rose", "sunset", "violet"),
            "art": '<circle cx="44" cy="52" r="34"/><circle cx="44" cy="52" r="22"/><circle cx="44" cy="52" r="10"/><path d="M44 52L82 14M72 12h12v12"/>'},
    "creative": {"name": "Creative & design", "themes": ("plum", "violet", "rose"),
            "art": '<path d="M12 76C26 24 70 72 84 20"/><path d="M12 76l14-30M84 20L70 50" opacity=".6"/><rect x="7" y="71" width="10" height="10" rx="1"/><rect x="79" y="15" width="10" height="10" rx="1"/><circle cx="26" cy="46" r="3"/><circle cx="70" cy="50" r="3"/>'},
    "photography": {"name": "Photography & media", "themes": ("slate", "stone", "charcoal"),
            "art": '<circle cx="48" cy="48" r="36"/><circle cx="48" cy="48" r="15"/><path d="M84.0 48.0 L53.1 62.1 M66.0 79.2 L38.4 59.5 M30.0 79.2 L33.2 45.4 M12.0 48.0 L42.9 33.9 M30.0 16.8 L57.6 36.5 M66.0 16.8 L62.8 50.6"/>'},
    "music": {"name": "Music & entertainment", "themes": ("violet", "slate", "plum"),
            "art": '<path d="M10 48v0M20 40v16M30 28v40M40 16v64M50 30v36M60 20v56M70 36v24M80 42v12M88 48v0"/>'},
    "sports": {"name": "Sports & fitness", "themes": ("rose", "slate", "blue"),
            "art": '<path d="M6 86C28 64 52 36 90 22M6 70C26 50 46 28 80 10M22 90C44 72 66 50 92 40"/><path d="M14 30h20M8 40h14" opacity=".6"/>'},
    "food": {"name": "Food & hospitality", "themes": ("espresso", "olive", "amber"),
            "art": '<path d="M20 42h46v16a18 18 0 0 1-18 18h-10a18 18 0 0 1-18-18zM66 48h6a8 8 0 0 1 0 16h-8M14 84h58"/><path d="M32 32c-4-5 4-9 0-16M44 32c-4-5 4-9 0-16M56 32c-4-5 4-9 0-16"/>'},
    "agriculture": {"name": "Agriculture & farming", "themes": ("forest", "olive", "emerald"),
            "art": '<path d="M48 82V42M48 58c-18 0-26-12-26-26 18 0 26 12 26 26zM48 48c0-16 10-26 28-26 0 16-10 26-28 26z"/><path d="M6 86h84M14 78h68" opacity=".6"/>'},
    "logistics": {"name": "Logistics & transport", "themes": ("sunset", "blue", "steel"),
            "art": '<path d="M16 78c18 0 14-30 32-30s14-28 32-28" stroke-dasharray="4 6"/><circle cx="14" cy="78" r="5"/><path d="M80 34c-7-8-10-12-10-17a10 10 0 0 1 20 0c0 5-3 9-10 17z"/><circle cx="80" cy="17" r="3"/>'},
}
NONE_NAME = "None"


def art(key: str) -> Markup:
    """The drawing of a profession, or nothing."""
    p = PROFESSIONS.get(key or "")
    if not p:
        return Markup("")
    return Markup('<svg viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                  'stroke-linejoin="round" aria-hidden="true" focusable="false">%s</svg>') % Markup(p["art"])
