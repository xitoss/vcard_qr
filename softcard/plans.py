"""Account plans.

Basic (internally "free") gets the contact essentials. Premium unlocks every
portfolio section (see profile_schema.PREMIUM_KEYS) and more profiles.
The limits (profiles per account, changes to an event's or invitation's
details) are set in the admin panel, Settings > Usage (usage.LIMITS).
Events and invitations: on Basic each new one costs a credit and stays live a
set number of days (usage.py), Premium has no limit.

An account is Premium while it has an active Paddle subscription, or a
complimentary grant from the admin panel (users.plan = "premium").
"""

from typing import Any, Dict, Optional

from .paddle import ACTIVE_STATUSES

FREE = "free"
PREMIUM = "premium"
PLANS = (FREE, PREMIUM)



def plan_info(plan: str, subscription: Optional[Dict[str, Any]] = None) -> Dict:
    subscribed = bool(subscription and subscription.get("status") in ACTIVE_STATUSES)
    premium = plan == PREMIUM or subscribed
    from . import usage
    limits = usage.limits()
    return {
        "id": PREMIUM if premium else FREE,
        "name": "Premium" if premium else "Basic",
        "premium": premium,
        "complimentary": plan == PREMIUM,
        "subscription": subscription if subscribed else None,
        "max_profiles": limits["premium_profiles"] if premium else limits["free_profiles"],
        "event_edits": limits["event_edits"],
        "invitation_edits": limits["invitation_edits"],
        "job_edits": limits["job_edits"],
    }
