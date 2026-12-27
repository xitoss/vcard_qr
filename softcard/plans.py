"""Account plans.

Basic (internally "free") gets the contact essentials. Premium unlocks every
portfolio section (see profile_schema.PREMIUM_KEYS) and more profiles.
The limits (profiles per account, changes to an event's or invitation's
details) are set in the admin panel, Settings > Usage (usage.LIMITS).
Events and invitations: on Basic each new one costs a credit and stays live a
set number of days (usage.py), Premium has no limit.

An account is Premium while it has an active Paddle subscription, or a
complimentary grant from the admin panel (users.plan = "premium").

During the free trial ("trialing") the account has every Premium feature, but
events, invitations and jobs follow the Basic rules (credits, an end date)
until the first payment: "unlimited" is only true for a paid subscription
("active") or a complimentary grant. A subscription whose payment failed
("past_due") keeps Premium but uses credits until the payment goes through.
"""

from typing import Any, Dict, Optional

from .paddle import ACTIVE_STATUSES

FREE = "free"
PREMIUM = "premium"
PLANS = (FREE, PREMIUM)



def plan_info(plan: str, subscription: Optional[Dict[str, Any]] = None) -> Dict:
    subscribed = bool(subscription and subscription.get("status") in ACTIVE_STATUSES)
    premium = plan == PREMIUM or subscribed
    paid = plan == PREMIUM or bool(subscribed and subscription.get("status") == "active")
    from . import usage
    limits = usage.limits()
    return {
        "id": PREMIUM if premium else FREE,
        "name": "Premium" if premium else "Basic",
        "premium": premium,
        "complimentary": plan == PREMIUM,
        "unlimited": paid,                      # no credits, no end date (events, invitations, jobs)
        "trial": premium and not paid and bool(subscribed and subscription.get("status") == "trialing"),
        "subscription": subscription if subscribed else None,
        "max_profiles": limits["premium_profiles"] if premium else limits["free_profiles"],
        "event_edits": limits["event_edits"],
        "invitation_edits": limits["invitation_edits"],
        "job_edits": limits["job_edits"],
    }
