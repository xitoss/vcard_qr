"""Referrals (V4): invite people, get credits while they pay.

Every account has an invite link, /r/<code> (the code is made the first time
the Account page shows it). Opening it remembers "friend" and the code in the
visitor cookie of analytics.py, so an account made within 30 days is saved with
users.referred_by = the inviter.

When an invited account pays for Premium (a completed transaction of its
subscription, saved by analytics.record_payment), the inviter gets 1 credit per
month paid: 1 for a monthly payment, 12 for a yearly one. Each payment counts
once (credit_entries reason 'referral', ref = the transaction). Rules:
  - only real payments count: the free trial gives nothing, and neither do credit packs;
  - no credits when the payment comes from the inviter's own Paddle customer;
  - a refunded payment takes its credits back, as far as they aren't used yet
    ('referral_back').
Premium inviters get the credits too: they wait on the account for later.
"""

import secrets
from typing import Any, Dict, Optional

from flask import Blueprint, current_app, redirect

from . import analytics, repo, usage

bp = Blueprint("referrals", __name__)

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
CODE_LENGTH = 8
MONTHS = {"month": 1, "year": 12}


def _db():
    return current_app.extensions["softcard.db"]


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def code_of(user_id: int) -> str:
    """The account's invite code, made the first time."""
    for _ in range(5):
        code = repo.ensure_referral_code(_db(), user_id, new_code())
        if code:
            return code
    raise RuntimeError("could not make an invite code")


def link_of(user_id: int) -> str:
    from .profiles import base_url
    return "%s/r/%s" % (base_url(), code_of(user_id))


def stats(user_id: int) -> Dict[str, int]:
    return repo.referral_stats(_db(), user_id)


def credit_for_payment(payment: Optional[Dict[str, Any]]) -> Optional[str]:
    """A new payment (analytics.record_payment): credits for whoever invited the buyer, if any."""
    if not payment or payment["kind"] not in MONTHS or not payment["user_id"]:
        return None
    inviter = repo.referred_by(_db(), payment["user_id"])
    if not inviter:
        return None
    if payment["paddle_customer_id"] and payment["paddle_customer_id"] in repo.customer_ids(_db(), inviter):
        current_app.logger.warning("referral: payment %s is from the inviter's own customer", payment["paddle_transaction_id"])
        return "self"
    n = MONTHS[payment["kind"]]
    added = repo.add_referral_credits(_db(), inviter, n, payment["paddle_transaction_id"])
    current_app.logger.info("referral: %s %d credits for user %s (payment %s of user %s)", "added" if added else "already had",
                            n, inviter, payment["paddle_transaction_id"], payment["user_id"])
    return "ok" if added else "duplicate"


def take_back(transaction_id: str) -> int:
    """A refunded payment: take back its referral credits, but only those not used yet. Returns how many."""
    entry = repo.referral_entry(_db(), transaction_id)
    if not entry:
        return 0
    left = usage.free_credits() + repo.credit_balance(_db(), entry["user_id"])
    n = min(entry["delta"], max(0, left))
    if n > 0 and repo.take_back_referral(_db(), entry["user_id"], n, transaction_id):
        current_app.logger.info("referral: took back %d credits of user %s (payment %s refunded)", n, entry["user_id"], transaction_id)
        return n
    return 0


@bp.get("/r/<code>")
def invite_link(code: str):
    """A friend's invite link: remember who invited, then show the home page."""
    resp = redirect("/")
    code = code.lower()
    if len(code) == CODE_LENGTH and all(c in ALPHABET for c in code) and repo.user_by_referral_code(_db(), code):
        analytics.set_from_cookie(resp, "friend", code, "invite-link")
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp
