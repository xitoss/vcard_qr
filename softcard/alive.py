"""Alive profiles (plan W): a profile page with a 3D character that introduces the owner.

Step W1 is the page itself, shown with sample details at /sample. The creator, /a/<id> and the
Premium rules come in W2.

  GET /sample                 the sample alive profile ("Your Name" and placeholder details)
  GET /sample?view=plain      the same details as a simple page, for a visitor in a hurry
  GET /sample/contact.vcf     its Save contact file

The page draws the name, Save contact, Plain view, the menu and a still picture of the character
first. alive.js then loads three.js and alive-3d.js and swaps in the 3D character (same box), or
keeps the still picture when 3D is missing, slow or "reduce motion" is on.
"""

from typing import Any, Dict, List

from flask import Blueprint, Response, render_template, request

from . import alive_lines
from .vcard import build_vcard

bp = Blueprint("alive", __name__)

# The model file of each character, per gender (alive-3d.js CHARACTERS has the same, with colour areas).
MODELS: Dict[str, Dict[str, str]] = {
    "general": {"male": "male_d", "female": "female_b"},
}

# The sections an alive profile can show, in their default order (plan W.5).
SECTIONS: List[Dict[str, str]] = [
    {"key": "photo", "label": "Photo", "move": "point"},
    {"key": "about", "label": "About me", "move": "point"},
    {"key": "contact", "label": "Contact", "move": "card"},
    {"key": "work", "label": "Work", "move": "point"},
    {"key": "experience", "label": "Experience", "move": "nod"},
    {"key": "education", "label": "Education", "move": "nod"},
    {"key": "skills", "label": "Skills", "move": "point"},
    {"key": "projects", "label": "Projects", "move": "point"},
    {"key": "certifications", "label": "Certifications", "move": "nod"},
    {"key": "languages", "label": "Languages", "move": "nod"},
    {"key": "links", "label": "Links", "move": "point"},
]

# Placeholder details only: never a made-up person.
SAMPLE: Dict[str, Any] = {
    "name": "Your Name",
    "initials": "YN",
    "title": "Your Job Title",
    "company": "Your Company Name",
    "about": ("This is where you tell visitors who you are, what you do and what you enjoy. "
              "Two or three short sentences are enough. Your character reads it out for you."),
    "phone": "+1 555 0100",
    "email": "you@example.com",
    "website": "https://example.com",
    "location": "Your City",
    "experience": [
        {"role": "Your Job Title", "place": "Your Company Name", "years": "2022 – now"},
        {"role": "Your Earlier Job Title", "place": "Your Earlier Company", "years": "2019 – 2022"},
    ],
    "education": [
        {"what": "Your Degree", "where": "Your University", "years": "2015 – 2019"},
    ],
    "skills": ["Communication", "Teamwork", "Problem solving", "Planning", "Customer care", "Leadership"],
    "projects": [
        {"name": "Your Project", "text": "One line about what you made and why it matters."},
        {"name": "Your Other Project", "text": "Another short line about your work."},
    ],
    "certifications": [
        {"name": "Your Certificate", "by": "The Organisation That Gave It", "year": "2023"},
    ],
    "languages": [
        {"name": "English", "level": "Fluent"},
        {"name": "Malay", "level": "Fluent"},
    ],
    "links": [
        {"label": "Website", "url": "https://example.com"},
        {"label": "LinkedIn", "url": "https://www.linkedin.com/"},
    ],
    # The character and where it stands (plan W.1 and W.4).
    "look": {"character": "general", "gender": "male", "skin": 2, "hair": "#3a2a22", "outfit": "#2b3445",
             "shoes": "#1f2430", "colour": "#14b8a6", "wheelchair": False},
    "theme": "simple",
    "accent": "teal",
    "still": "alive/still/sample.webp",
}


def _page(profile: Dict[str, Any], links: Dict[str, str]) -> str:
    sections = [s for s in SECTIONS if _has(profile, s["key"])]
    if request.args.get("view") == "plain":
        return render_template("alive/plain.html", p=profile, sections=sections, links=links)
    look = profile["look"]
    models = MODELS.get(look.get("character"), MODELS["general"])
    model = "alive/chars/%s.glb" % models["female" if look.get("gender") == "female" else "male"]
    return render_template("alive/page.html", p=profile, sections=sections, links=links,
                           lines=alive_lines.filled(profile), model=model)


def _has(profile: Dict[str, Any], key: str) -> bool:
    if key == "photo":
        return True  # the sample shows initials; W2 shows the owner's photo
    if key == "work":
        return bool(profile.get("title") or profile.get("company"))
    if key == "contact":
        return bool(profile.get("phone") or profile.get("email"))
    return bool(profile.get(key))


@bp.get("/sample")
def sample() -> str:
    return _page(SAMPLE, {"self": "/sample", "plain": "/sample?view=plain", "vcf": "/sample/contact.vcf"})


@bp.get("/sample/contact.vcf")
def sample_vcf() -> Response:
    p = SAMPLE
    text = build_vcard({"name": p["name"], "title": p["title"], "org": p["company"], "phone": p["phone"],
                        "email": p["email"], "website": p["website"]}, "softcard-alive-sample", None)
    resp = Response(text)
    resp.headers["Content-Type"] = "text/vcard; charset=utf-8"
    resp.headers["Content-Disposition"] = 'inline; filename="your-name.vcf"'
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp
