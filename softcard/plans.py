"""Account plans.

Basic (internally "free") gets the contact essentials. Premium unlocks every
portfolio section (see profile_schema.PREMIUM_KEYS) and more profiles.
Profile limits can be changed with FREE_MAX_PROFILES / PREMIUM_MAX_PROFILES.
"""

import os
from typing import Dict

FREE = "free"
PREMIUM = "premium"
PLANS = (FREE, PREMIUM)


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def plan_info(plan: str) -> Dict:
    premium = plan == PREMIUM
    return {
        "id": PREMIUM if premium else FREE,
        "name": "Premium" if premium else "Basic",
        "premium": premium,
        "max_profiles": (_env_int("PREMIUM_MAX_PROFILES", 25) if premium
                         else _env_int("FREE_MAX_PROFILES", 3)),
    }
