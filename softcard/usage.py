"""Usage: the limits of the plans, the free credits of Basic accounts, and which optional emails are sent.

Both are set in the admin panel (Settings > Usage); every save adds a row to
usage_settings and the newest one is in use. Without a row, DEFAULTS apply.

Credits: a Basic account has the free credits of the settings, plus its rows in
credit_entries (repo.credit_totals). Creating something that costs credits
(see COSTS) takes them away; an admin's gift or a credit pack bought through
Paddle (handle_purchase; the packs are set in Prices, pricing.PACKS) adds some.
Deleting doesn't give credits back. Paid Premium accounts use no credits and have no
limit. During the free trial, events, invitations and jobs follow the Basic rules
(credits and an end date) until the first payment: plans.plan_info "unlimited".
Profiles don't use credits: they keep their own limit (LIMITS).

Limits: profiles per account on each plan, changes to an event's, an
invitation's or a published job's details, and how long a Basic event,
invitation or job stays live
(days after it was made: its date must fall within them, so it can't be moved
to be used again). plans.plan_info reads them.

Emails: messages about the account itself (codes, password, email address,
two-step sign-in) are always sent. The ones in OPTIONAL_EMAILS go out only while
they are switched on here, because every email counts against the daily limit
of the mail provider.
"""

from typing import Any, Dict, Optional

from datetime import datetime, timedelta, timezone

from flask import current_app, g, has_app_context

from . import repo
from .validation import ValidationError

COSTS = {"event": 1, "invitation": 1, "job": 1, "wish": 1}   # credits per new item (a job: when first published)
FIXED_DAYS = {"wish": 7}         # live for this long on every plan, Premium too (not an admin setting)
MAX_FREE_CREDITS = 1000
MAX_GRANT = 1000

# kind (mailer.EMAILS) -> (name in the admin panel, who gets it and when)
OPTIONAL_EMAILS = {
    "contact_received": ("Shared contact details", "The profile owner, when a visitor shares their details."),
    "event_guest": ("Event: somebody joined", "The event's host, when a guest joins (if the host left it on for the event)."),
    "event_joined": ("Event: the guest's confirmation", "The guest, after joining, with a link to their event card."),
    "invitation_reply": ("Invitation: a guest replied", "The host, when a guest replies (if the host left it on for the invitation)."),
    "job_application": ("Job application confirmations", "The applicant, with the link that confirms the application and tracks it. When off, applications reach the employer at once, marked \"Email not confirmed\"."),
}
# key -> (label, smallest, largest, default)
LIMITS = {
    "free_profiles": ("Profiles on Basic", 1, 1000, 3),
    "premium_profiles": ("Profiles on Premium", 1, 1000, 25),
    "event_edits": ("Changes to an event's details", 0, 100, 5),
    "invitation_edits": ("Changes to an invitation's details", 0, 100, 5),
    "event_days": ("Days a Basic event stays live", 1, 3650, 90),
    "invitation_days": ("Days a Basic invitation stays live", 1, 3650, 90),
    "job_edits": ("Changes to a job's details", 0, 100, 5),
    "job_days": ("Days a Basic job stays live", 1, 3650, 90),
    "premium_alive": ("Animated Profiles on Premium", 0, 100, 1),
}
DEFAULTS = {"free_credits": 3, "emails": {kind: True for kind in OPTIONAL_EMAILS},
            "limits": {key: spec[3] for key, spec in LIMITS.items()}}


def _db():
    return current_app.extensions["softcard.db"]


def settings() -> Dict[str, Any]:
    """The newest save (with any missing keys from DEFAULTS), read once per request."""
    if "usage_settings" not in g:
        row = repo.usage_settings(_db())
        data = row["data"] if row else {}
        g.usage_settings = {"free_credits": data.get("free_credits", DEFAULTS["free_credits"]),
                            "emails": dict(DEFAULTS["emails"], **data.get("emails", {})),
                            "limits": dict(DEFAULTS["limits"], **data.get("limits", {}))}
    return g.usage_settings


def limits() -> Dict[str, int]:
    """LIMITS as saved; the defaults outside a request (no database to read)."""
    if not has_app_context() or "softcard.db" not in current_app.extensions:
        return dict(DEFAULTS["limits"])
    return settings()["limits"]


def live_until(user: Dict[str, Any], what: str) -> Optional[datetime]:
    """Until when a new event or invitation of this account stays live; None on paid Premium (no end)."""
    if user["plan_info"]["unlimited"]:
        return None
    return datetime.now(timezone.utc) + timedelta(days=limits()[what + "_days"])


def until_text(until: Optional[datetime], offset: int) -> str:
    """"25 March 2027, 18:30" in the owner's time ("" without an end)."""
    if until is None:
        return ""
    local = until.astimezone(timezone(timedelta(minutes=offset)))
    return "%d %s %d, %s" % (local.day, local.strftime("%B"), local.year, local.strftime("%H:%M"))


def check_live(starts: datetime, ends: Optional[datetime], until: Optional[datetime], what: str, offset: int) -> None:
    """The date must fall within the time a Basic event or invitation stays live."""
    if until is not None and (ends or starts) > until:
        day = until_text(until, offset)
        raise ValidationError("On Basic and during the free trial, %s stays live for %d days after it was made: pick a "
                              "date and time up to %s. Paid Premium has no limit." % ("an event" if what == "event" else "an invitation",
                                                         limits()[what + "_days"], day), "ends" if ends else "starts")


def free_credits() -> int:
    return settings()["free_credits"]


def email_on(kind: str) -> bool:
    """May this email be sent? Always yes for emails that aren't optional."""
    return settings()["emails"].get(kind, True)


def credits(user: Dict[str, Any]) -> Dict[str, Any]:
    """What the account has: total (free + added), used and left; total and left are None on paid Premium (no limit).
    "trial": the account is in its free trial, so it uses credits until the first payment."""
    if user["plan_info"]["unlimited"]:
        return {"unlimited": True, "trial": False, "free": None, "added": 0, "total": None, "used": 0, "left": None}
    t = repo.credit_totals(_db(), user["id"])
    total = free_credits() + t["added"]
    return {"unlimited": False, "trial": user["plan_info"]["trial"], "free": free_credits(), "added": t["added"], "total": total, "used": t["used"],
            "left": max(0, total - t["used"])}


def handle_purchase(event_id: str, event_type: str, data: Dict[str, Any]) -> Optional[str]:
    """A completed Paddle transaction: add the credits of the packs it paid for. None when it isn't a
    credit purchase. Each transaction counts once (its id is the ref), whether from a webhook or from
    reconcile.py. The number of credits comes from our own prices, never from the browser."""
    from . import pricing
    custom = data.get("custom_data") or {}
    if custom.get("purpose") != "credits":
        return None
    user_id, txn = str(custom.get("user_id") or ""), str(data.get("id") or "")
    if not user_id.isdecimal() or not txn:
        current_app.logger.warning("paddle %s %s: credit purchase without an account", event_type, event_id)
        return "invalid"
    n = 0
    for item in data.get("items") or []:
        price = (item.get("price") or {}).get("id") or item.get("price_id") or ""
        quantity = item.get("quantity") or 1
        n += pricing.pack_credits(str(price)) * (int(quantity) if str(quantity).isdecimal() else 1)
    if n <= 0:
        current_app.logger.warning("paddle %s %s: credit purchase with an unknown price", event_type, event_id)
        return "wrong-price"
    # Account ids start again at 1 in a new database: never give credits to an account newer than the payment.
    if not repo.user_existed(_db(), int(user_id), str(data.get("created_at") or datetime.now(timezone.utc).isoformat())):
        current_app.logger.warning("paddle %s %s: credits for an unknown account %s", event_type, event_id, user_id)
        return "unknown-user"
    added = repo.add_credits(_db(), int(user_id), n, "purchase", txn)
    current_app.logger.info("paddle %s %s: %s %d credits for user %s", event_type, event_id,
                            "added" if added else "already had", n, user_id)
    return "ok" if added else "duplicate"


def for_new(user: Dict[str, Any], what: str) -> Dict[str, Any]:
    """credits(), plus what a new `what` costs ("cost", None on paid Premium) and whether there are enough ("enough")."""
    c = dict(credits(user), cost=cost(user, what), days=FIXED_DAYS.get(what) or (None if user["plan_info"]["unlimited"] else limits()[what + "_days"]))
    c["enough"] = c["left"] is None or c["left"] >= c["cost"]
    return c


def no_credits(user: Dict[str, Any], what: str) -> str:
    """The message when a new `what` (event, invitation, job) needs a credit and none is left."""
    thing, things = {"event": ("for a new event", "events"), "invitation": ("for a new invitation", "invitations"),
                     "job": ("to publish a job", "jobs"), "wish": ("for a new wish card", "wish cards")}[what]
    if user["plan_info"]["trial"]:
        return ("You have no credits left %s. During the free trial, %s use credits: buy credits, or create as many "
                "as you like after your first payment." % (thing, things))
    return "You have no credits left %s. Buy credits, or upgrade to Premium to create as many as you like." % thing


def cost(user: Dict[str, Any], what: str) -> Optional[int]:
    """The credits a new `what` costs this account; None on paid Premium (free, no limit)."""
    return None if user["plan_info"]["unlimited"] else COSTS[what]


def validate(form: Dict[str, str]) -> Dict[str, Any]:
    """The form of the admin panel."""
    raw = form.get("free_credits", "").strip()
    if not raw.isdecimal() or int(raw) > MAX_FREE_CREDITS:
        raise ValidationError("Free credits: a whole number from 0 to %d." % MAX_FREE_CREDITS, "free_credits")
    out = {"free_credits": int(raw), "emails": {kind: form.get("email_" + kind) == "1" for kind in OPTIONAL_EMAILS}, "limits": {}}
    for key, (label, low, high, _) in LIMITS.items():
        raw = form.get(key, "").strip()
        if not raw.isdecimal() or not low <= int(raw) <= high:
            raise ValidationError("%s: a whole number from %d to %d." % (label, low, high), key)
        out["limits"][key] = int(raw)
    if out["limits"]["premium_profiles"] < out["limits"]["free_profiles"]:
        raise ValidationError("Profiles on Premium can't be fewer than on Basic.", "premium_profiles")
    return out
