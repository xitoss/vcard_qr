"""A safety net for webhooks that never arrive.

Paddle tells Softcard about payments with webhooks (billing.py). If one is
lost, somebody has paid and stays on Basic, or keeps Premium after cancelling.
So Softcard also asks Paddle:

  confirm()    about one payment, when the checkout page has been waiting for
               the webhook for some seconds (js/checkout.js)
  check_all()  once a day, about every subscription that isn't over and about
               the payments of the last days; also a button in the admin panel

Only what Paddle answers is used, never what a browser says, and it goes
through the same functions as the webhooks. A webhook that arrives later
changes nothing: subscriptions ignore anything older than what was applied, and
a sponsorship starts only once.

The API key needs to read transactions and subscriptions. Without that
permission the webhooks work as before, and the admin panel shows the problem.
"""

import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from flask import Flask, current_app

from . import paddle, pricing, repo, sponsors, usage

log = logging.getLogger(__name__)

JOB = "payments"
PAYMENT_DAYS = 7              # how far back check_all() looks for payments (repo keeps unpaid sponsor forms as long)
PAID = ("completed", "paid")
BATCH = 50                    # subscriptions per request
FIRST_CHECK = 60              # seconds after the start
CHECK_EVERY = 3600            # how often the thread looks whether the daily check is due


def _db():
    return current_app.extensions["softcard.db"]


def _api(function, *args):
    return function(pricing.environment(), current_app.config.get("PADDLE_API_KEY") or "", *args)


def _user_id(data: Dict[str, Any]) -> Any:
    value = (data.get("custom_data") or {}).get("user_id")
    return int(value) if isinstance(value, (int, str)) and str(value).isdecimal() else None


def _apply_subscription(sub: Dict[str, Any]) -> str:
    """Store a subscription as Paddle has it now."""
    fields = paddle.subscription_fields(sub)
    user_id, updated = _user_id(sub), str(sub.get("updated_at") or "")
    if not fields["paddle_subscription_id"] or not fields["paddle_customer_id"] or not fields["status"] or not updated:
        return "invalid"
    # Account ids start again at 1 in a new database: never give an account a
    # subscription that is older than the account.
    if user_id is not None and not repo.user_existed(_db(), user_id, str(sub.get("created_at") or updated)):
        user_id = None
    result = repo.apply_subscription_event(_db(), "check:%s:%s" % (fields["paddle_subscription_id"], updated),
                                           "subscription.checked", updated, fields, user_id)
    if result == "ok":
        log.warning("subscription %s was not up to date: now %s. Was a webhook lost?",
                    fields["paddle_subscription_id"], fields["status"])
    return result


def _apply_payment(txn: Dict[str, Any]) -> str:
    """A paid transaction: add the credits, or start the sponsorship or subscription it paid for, if that hasn't happened."""
    if txn.get("status") not in PAID:
        return "not-paid"
    result = usage.handle_purchase("check:%s" % txn.get("id"), "transaction.checked", txn)
    if result is None:
        result = sponsors.handle_transaction("check:%s" % txn.get("id"), "transaction.checked", txn)
    from .billing import record_payment
    record_payment(txn)
    if result is not None:
        return result
    sub_id = str(txn.get("subscription_id") or "")
    if not sub_id or repo.subscription_exists(_db(), sub_id):
        return "known" if sub_id else "ignored"
    return _apply_subscription(_api(paddle.get_subscription, sub_id))


def confirm(transaction_id: str) -> str:
    """Ask Paddle about one payment. Raises PaddleError."""
    return _apply_payment(_api(paddle.get_transaction, transaction_id))


def check_all() -> Dict[str, Any]:
    """Compare with Paddle: {"subscriptions": checked, "payments": checked, "corrected": n, "errors": [...]}."""
    result: Dict[str, Any] = {"subscriptions": 0, "payments": 0, "corrected": 0, "errors": []}

    def attempt(what: str, function, *args) -> Any:
        try:
            return function(*args)
        except paddle.PaddleError as exc:
            log.error("payments check, %s: %s", what, exc)
            reason = ("Paddle refused the API key. It needs the permissions Transactions: Read and Subscriptions: Write."
                      if exc.status in (401, 403) else "Paddle couldn't be reached. Softcard tries again in an hour.")
            if reason not in result["errors"]:
                result["errors"].append(reason)
            return None

    ids: List[str] = repo.open_subscription_ids(_db())
    for i in range(0, len(ids), BATCH):
        for sub in attempt("subscriptions", _api, paddle.list_subscriptions, ids[i:i + BATCH]) or []:
            result["subscriptions"] += 1
            result["corrected"] += _apply_subscription(sub) == "ok"
    since = (datetime.now(timezone.utc) - timedelta(days=PAYMENT_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for txn in attempt("payments", _api, paddle.list_payments, since) or []:
        result["payments"] += 1
        result["corrected"] += attempt("payment %s" % txn.get("id"), _apply_payment, txn) == "ok"
    return result


def run() -> Dict[str, Any]:
    """check_all(), with the result kept for the admin panel."""
    try:
        result = check_all()
    except Exception:
        log.exception("payments check failed")
        result = {"subscriptions": 0, "payments": 0, "corrected": 0, "errors": ["The check stopped with an error. See the logs."]}
    repo.finish_job(_db(), JOB, result)
    log.info("payments check: %s", result)
    return result


def run_if_due() -> bool:
    """The daily check, unless it ran in the last day (in the last hour if it failed)."""
    if not current_app.config.get("PADDLE_API_KEY") or not repo.claim_job(_db(), JOB):
        return False
    run()
    return True


def start(app: Flask) -> None:
    """Run the daily check in the background. The database remembers when it last ran."""
    def loop() -> None:
        wait = FIRST_CHECK
        while not stop.wait(wait):
            wait = CHECK_EVERY
            try:
                with app.app_context():
                    run_if_due()
            except Exception:                 # for example the database restarting: try again next time
                log.exception("payments check could not start")

    stop = threading.Event()
    threading.Thread(target=loop, name="payments-check", daemon=True).start()
