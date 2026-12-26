"""Usage: the free credits of Basic accounts, and which optional emails are sent.

Both are set in the admin panel (Settings > Usage); every save adds a row to
usage_settings and the newest one is in use. Without a row, DEFAULTS apply.

Credits: a Basic account has the free credits of the settings, plus its rows in
credit_entries (repo.credit_totals). Creating something that costs credits
(see COSTS) takes them away; an admin's gift or, later, a purchase adds some.
Deleting doesn't give credits back. Premium accounts use no credits and have no
limit. Profiles don't use credits: they keep their own limit (plans.py).

Emails: messages about the account itself (codes, password, email address,
two-step sign-in) are always sent. The ones in OPTIONAL_EMAILS go out only while
they are switched on here, because every email counts against the daily limit
of the mail provider.
"""

from typing import Any, Dict, Optional

from flask import current_app, g

from . import repo
from .validation import ValidationError

COSTS = {"event": 1, "invitation": 1}        # credits per new item
MAX_FREE_CREDITS = 1000
MAX_GRANT = 1000

# kind (mailer.EMAILS) -> (name in the admin panel, who gets it and when)
OPTIONAL_EMAILS = {
    "contact_received": ("Shared contact details", "The profile owner, when a visitor shares their details."),
    "event_guest": ("Event: somebody joined", "The event's host, when a guest joins (if the host left it on for the event)."),
    "event_joined": ("Event: the guest's confirmation", "The guest, after joining, with a link to their event card."),
    "invitation_reply": ("Invitation: a guest replied", "The host, when a guest replies (if the host left it on for the invitation)."),
}
DEFAULTS = {"free_credits": 3, "emails": {kind: True for kind in OPTIONAL_EMAILS}}


def _db():
    return current_app.extensions["softcard.db"]


def settings() -> Dict[str, Any]:
    """The newest save (with any missing keys from DEFAULTS), read once per request."""
    if "usage_settings" not in g:
        row = repo.usage_settings(_db())
        data = row["data"] if row else {}
        g.usage_settings = {"free_credits": data.get("free_credits", DEFAULTS["free_credits"]),
                            "emails": dict(DEFAULTS["emails"], **data.get("emails", {}))}
    return g.usage_settings


def free_credits() -> int:
    return settings()["free_credits"]


def email_on(kind: str) -> bool:
    """May this email be sent? Always yes for emails that aren't optional."""
    return settings()["emails"].get(kind, True)


def credits(user: Dict[str, Any]) -> Dict[str, Any]:
    """What the account has: total (free + added), used and left; total and left are None on Premium (no limit)."""
    if user["plan_info"]["premium"]:
        return {"premium": True, "free": None, "added": 0, "total": None, "used": 0, "left": None}
    t = repo.credit_totals(_db(), user["id"])
    total = free_credits() + t["added"]
    return {"premium": False, "free": free_credits(), "added": t["added"], "total": total, "used": t["used"],
            "left": max(0, total - t["used"])}


def for_new(user: Dict[str, Any], what: str) -> Dict[str, Any]:
    """credits(), plus what a new `what` costs ("cost", None on Premium) and whether there are enough ("enough")."""
    c = dict(credits(user), cost=cost(user, what))
    c["enough"] = c["left"] is None or c["left"] >= c["cost"]
    return c


def cost(user: Dict[str, Any], what: str) -> Optional[int]:
    """The credits a new `what` costs this account; None on Premium (free, no limit)."""
    return None if user["plan_info"]["premium"] else COSTS[what]


def validate(form: Dict[str, str]) -> Dict[str, Any]:
    """The form of the admin panel."""
    raw = form.get("free_credits", "").strip()
    if not raw.isdecimal() or int(raw) > MAX_FREE_CREDITS:
        raise ValidationError("Free credits: a whole number from 0 to %d." % MAX_FREE_CREDITS, "free_credits")
    return {"free_credits": int(raw), "emails": {kind: form.get("email_" + kind) == "1" for kind in OPTIONAL_EMAILS}}
