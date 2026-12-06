"""Account plans.

Basic (internally "free") gets the contact essentials. Premium unlocks every
portfolio section (see profile_schema.PREMIUM_KEYS) and more profiles.
Profile limits can be changed with FREE_MAX_PROFILES / PREMIUM_MAX_PROFILES.

An account is Premium while it has an active Paddle subscription, or a
complimentary grant from the admin panel (users.plan = "premium").
"""

import os
from typing import Any, Dict, Optional

from .paddle import ACTIVE_STATUSES

FREE = "free"
PREMIUM = "premium"
PLANS = (FREE, PREMIUM)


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
    }


# What the site shows for Premium. The amounts charged are set on the prices
# in the Paddle dashboard: keep these labels (and the trial) the same as there.
def _amount(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


def _saving(monthly: str, yearly: str) -> int:
    try:
        m, y = float(monthly.lstrip("$US ")), float(yearly.lstrip("$US "))
        return max(0, round(100 * (1 - y / (12 * m))))
    except (ValueError, ZeroDivisionError):
        return 0


_MONTHLY = _amount("PREMIUM_PRICE_MONTHLY", "$2")
_YEARLY = _amount("PREMIUM_PRICE_YEARLY", "$10")
PRICES = {
    "month": {"id": "month", "name": "Monthly", "amount": _MONTHLY, "per": "month", "saving": 0},
    "year": {"id": "year", "name": "Yearly", "amount": _YEARLY, "per": "year", "saving": _saving(_MONTHLY, _YEARLY)},
}
TRIAL_DAYS = max(0, _env_int("PREMIUM_TRIAL_DAYS", 7)) if os.environ.get("PREMIUM_TRIAL_DAYS") != "0" else 0
