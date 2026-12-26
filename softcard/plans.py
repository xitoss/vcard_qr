"""Account plans.

Basic (internally "free") gets the contact essentials. Premium unlocks every
portfolio section (see profile_schema.PREMIUM_KEYS) and more profiles.
Profile limits can be changed with FREE_MAX_PROFILES / PREMIUM_MAX_PROFILES.
Events: Basic may create FREE_EVENT_QUOTA events in total (Premium has no
limit), and each event's details can be changed EVENT_EDIT_LIMIT times.
Invitations: Basic may create FREE_INVITATION_QUOTA (1) in total, Premium has no
limit, and each can be changed INVITATION_EDIT_LIMIT times.

An account is Premium while it has an active Paddle subscription, or a
complimentary grant from the admin panel (users.plan = "premium").
"""

import os
from typing import Any, Dict, Optional

from .paddle import ACTIVE_STATUSES

FREE = "free"
PREMIUM = "premium"
PLANS = (FREE, PREMIUM)

# Planned: Basic gets this many free credits to spend on any feature, and can buy more when
# they run out (no subscription needed), with no Softcard branding on any plan. Only the
# landing page shows it so far; the number moves to the admin settings with that work.
FREE_CREDITS = 3


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def plan_info(plan: str, subscription: Optional[Dict[str, Any]] = None) -> Dict:
    subscribed = bool(subscription and subscription.get("status") in ACTIVE_STATUSES)
    premium = plan == PREMIUM or subscribed
    return {
        "id": PREMIUM if premium else FREE,
        "name": "Premium" if premium else "Basic",
        "premium": premium,
        "complimentary": plan == PREMIUM,
        "subscription": subscription if subscribed else None,
        "max_profiles": (_env_int("PREMIUM_MAX_PROFILES", 25) if premium
                         else _env_int("FREE_MAX_PROFILES", 3)),
        "event_quota": None if premium else _env_int("FREE_EVENT_QUOTA", 3),     # None = no limit
        "event_edits": _env_int("EVENT_EDIT_LIMIT", 5),
        "invitation_quota": None if premium else _env_int("FREE_INVITATION_QUOTA", 1),     # None = no limit
        "invitation_edits": _env_int("INVITATION_EDIT_LIMIT", 5),
    }
