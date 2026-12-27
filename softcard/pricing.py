"""What Softcard sells: the Premium, sponsorship and credit pack prices.

Managers set them in the admin panel (Prices): they paste the ID of a price in
Paddle (pri_...), and the amount, billing period and trial are read from Paddle,
so the website shows what Paddle charges. Each save is a row in
billing_settings; the newest row of the Paddle environment in use counts.

Until the first save, the settings in the environment are used (CONFIG_KEYS).
PADDLE_ENV, the keys and the webhook secret always stay in the environment.

The settings are a dict:

  month, year, month_no_trial, year_no_trial, sponsor
                         {"id": "pri_..." ("" = not for sale), "label": "$2",
                          "amount": 200 or None, "currency": "USD", "trial_days": 7}
  pack1, pack2, pack3    the same, plus "credits": 5, what one pack gives (0 when not for sale)
  sponsor_duration       "5 months"
  sponsor_max            12 (0 = no limit)

One free trial per account: in Paddle a trial belongs to the price, so accounts
that have had a subscription before are sold month_no_trial and year_no_trial
(see offer_to()). Until both are set, they get the trial again.
"""

import re
from typing import Any, Callable, Dict, List, NoReturn, Optional, Set, Tuple

from flask import current_app, g

from . import paddle, repo
from .validation import ValidationError

PACKS = ("pack1", "pack2", "pack3")              # credit packs, one-time (usage.py spends the credits)
KINDS = ("month", "year", "month_no_trial", "year_no_trial", "sponsor") + PACKS
NAMES = {"month": "Premium monthly", "year": "Premium yearly", "month_no_trial": "Premium monthly, no trial",
         "year_no_trial": "Premium yearly, no trial", "sponsor": "Sponsorship",
         "pack1": "Credit pack 1", "pack2": "Credit pack 2", "pack3": "Credit pack 3"}
INTERVALS = {"month": "month", "year": "year", "month_no_trial": "month", "year_no_trial": "year", "sponsor": None,
             "pack1": None, "pack2": None, "pack3": None}
MAX_PACK_CREDITS = 1000
NO_PRICE = {"id": "", "label": "", "amount": None, "currency": "", "trial_days": 0}
CONFIG_KEYS = ("PADDLE_PRICE_MONTHLY", "PADDLE_PRICE_YEARLY", "PADDLE_SPONSOR", "PREMIUM_PRICE_MONTHLY",
               "PREMIUM_PRICE_YEARLY", "PREMIUM_TRIAL_DAYS", "SPONSOR_PRICE", "SPONSOR_DURATION", "SPONSOR_MAX")
PRICE_ID_RE = re.compile(r"^pri_[a-z0-9]{26}$")
DURATION_RE = re.compile(r"^\s*(\d{1,3})\s*(day|week|month|year)s?\s*$", re.I)
DEFAULT_SPONSOR_MAX = 12
SPONSOR_MAX_LIMIT = 500
TRIAL_UNITS = {"day": 1, "week": 7}


def parse_duration(value: str) -> Optional[Dict[str, Any]]:
    """'5 Months' -> {"interval": "5 months" (for PostgreSQL), "label": "5 months", "n": 5, "unit": "month"},
    or None if invalid."""
    match = DURATION_RE.match(value or "")
    if not match or int(match.group(1)) < 1:
        return None
    n, unit = int(match.group(1)), match.group(2).lower()
    text = "%d %s%s" % (n, unit, "" if n == 1 else "s")
    return {"interval": text, "label": text, "n": n, "unit": unit}


# --------------------------------------------------------- settings in use

def from_env(config: Any) -> Dict[str, Any]:
    """The settings in the environment, used until the first save in the admin panel."""
    trial = int(config.get("PREMIUM_TRIAL_DAYS") or 0)

    def price(id_key: str, label_key: str, days: int) -> Dict[str, Any]:
        return {"id": config.get(id_key) or "", "label": config.get(label_key) or "", "amount": None,
                "currency": "", "trial_days": days}

    limit = str(config.get("SPONSOR_MAX") or "")
    return {
        "month": price("PADDLE_PRICE_MONTHLY", "PREMIUM_PRICE_MONTHLY", trial),
        "year": price("PADDLE_PRICE_YEARLY", "PREMIUM_PRICE_YEARLY", trial),
        "month_no_trial": dict(NO_PRICE), "year_no_trial": dict(NO_PRICE),      # only in the admin panel
        "sponsor": price("PADDLE_SPONSOR", "SPONSOR_PRICE", 0),
        **{pack: dict(NO_PRICE, credits=0) for pack in PACKS},                 # only in the admin panel
        "sponsor_duration": config.get("SPONSOR_DURATION") or "",
        "sponsor_max": int(limit) if limit.isdigit() else DEFAULT_SPONSOR_MAX,
    }


def environment() -> str:
    return "production" if current_app.config.get("PADDLE_ENV") == "production" else "sandbox"


def complete(data: Dict[str, Any]) -> Dict[str, Any]:
    """Saved settings with every kind of price: a save can be older than a kind."""
    return dict({kind: dict(NO_PRICE, credits=0) if kind in PACKS else dict(NO_PRICE) for kind in KINDS}, **data)


def current_row() -> Optional[Dict[str, Any]]:
    """The newest save for this environment, read once per request."""
    if "billing_settings" not in g:
        row = repo.billing_settings(current_app.extensions["softcard.db"], environment())
        g.billing_settings = dict(row, data=complete(row["data"])) if row else None
    return g.billing_settings


def settings() -> Dict[str, Any]:
    row = current_row()
    return row["data"] if row else from_env(current_app.config)


def price_id(kind: str) -> str:
    return settings()[kind]["id"]


def _saving(month: Dict[str, Any], year: Dict[str, Any]) -> Tuple[int, int]:
    """What a year saves compared with twelve months: (percent, free months).

    Free months only when the saving is exactly a whole number of months, such as
    $2.80 a month and $28 a year (2 months free); otherwise 0, and the percent is shown.
    """
    try:
        if month["amount"] is not None and year["amount"] is not None:
            m, y = float(month["amount"]), float(year["amount"])
        else:
            m, y = float(month["label"].lstrip("$US ")), float(year["label"].lstrip("$US "))
        if m <= 0 or y <= 0:
            return 0, 0
        off = 12 * m - y
        months = round(off / m)
        whole = 1 <= months <= 11 and abs(off - months * m) <= 1e-6 * 12 * m
        return max(0, round(100 * off / (12 * m))), months if whole else 0
    except (ValueError, ZeroDivisionError):
        return 0, 0


def premium_prices() -> Dict[str, Dict[str, Any]]:
    """What the site shows for Premium."""
    s = settings()
    saving, free_months = _saving(s["month"], s["year"])
    return {
        "month": {"id": "month", "name": "Monthly", "amount": s["month"]["label"], "per": "month", "saving": 0, "free_months": 0},
        "year": {"id": "year", "name": "Yearly", "amount": s["year"]["label"], "per": "year",
                 "saving": saving, "free_months": free_months},
    }


def trial_days() -> int:
    """The free trial of a new subscriber."""
    return settings()["month"]["trial_days"]          # check() makes sure that both prices have the same trial


def offer_to(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Which prices this user (None: a visitor) is sold:
    {"month": "pri_...", "year": "pri_...", "trial_days": 7, "trial_used": False}."""
    s = settings()
    days = trial_days()
    if (user and days and s["month_no_trial"]["id"] and s["year_no_trial"]["id"]
            and repo.latest_subscription(current_app.extensions["softcard.db"], user["id"])):
        return {"month": s["month_no_trial"]["id"], "year": s["year_no_trial"]["id"], "trial_days": 0, "trial_used": True}
    return {"month": s["month"]["id"], "year": s["year"]["id"], "trial_days": days, "trial_used": False}


def sponsor_price_ids() -> Set[str]:
    """Every sponsorship price this site has used. Somebody can be paying the
    old price at the moment it is changed: that payment still counts."""
    known = repo.saved_price_ids(current_app.extensions["softcard.db"], environment(), "sponsor")
    return (known | {price_id("sponsor"), current_app.config.get("PADDLE_SPONSOR") or ""}) - {""}


def credit_packs() -> List[Dict[str, Any]]:
    """The credit packs for sale, smallest first: [{"kind": "pack1", "credits": 5, "label": "$3", ...}]."""
    s = settings()
    packs = [dict(s[kind], kind=kind) for kind in PACKS if s[kind]["id"] and s[kind].get("credits")]
    return sorted(packs, key=lambda p: p["credits"])


def pack_credits(price_id: str) -> int:
    """How many credits one pack of this price gives; 0 if it was never a credit pack here.
    Looks at every save, newest first: somebody can be paying the old price at the moment it changes."""
    if not price_id:
        return 0
    s = settings()
    for kind in PACKS:
        if s[kind]["id"] == price_id and s[kind].get("credits"):
            return int(s[kind]["credits"])
    return repo.saved_pack_credits(current_app.extensions["softcard.db"], environment(), PACKS).get(price_id, 0)


# ----------------------------------------------------- checking new prices

def _cycle_text(cycle: Dict[str, Any]) -> str:
    if not cycle:
        return "a one-time price"
    n = cycle.get("frequency")
    return "billed every %s" % cycle.get("interval") if n == 1 else "billed every %s %ss" % (n, cycle.get("interval"))


def _read(kind: str, value: str, fetch: Callable[[str], Dict[str, Any]], env: str, warnings: List[str],
          several: List[str]) -> Dict[str, Any]:
    """One price, read from Paddle and checked. Raises ValidationError. Adds its
    name to several if buyers can change the quantity."""
    interval = INTERVALS[kind]
    name, account = NAMES[kind], "live" if env == "production" else "sandbox"

    def refuse(message: str) -> NoReturn:
        raise ValidationError("%s: %s" % (name, message), kind)

    if value.startswith("pro_"):
        refuse("this is the ID of a product. Open the product in Paddle and copy the ID of its price, which starts with pri_.")
    if not PRICE_ID_RE.match(value):
        refuse("a price ID is pri_ followed by 26 letters and numbers. Copy it again from Paddle.")
    try:
        price = fetch(value)
    except paddle.PaddleError as exc:
        current_app.logger.warning("price check: %s", exc)
        if exc.status == 404:
            refuse("your %s Paddle account has no price with this ID. Is it from the other account?" % account)
        if exc.status in (401, 403):
            refuse("Paddle refused our API key. Check that PADDLE_API_KEY belongs to the %s account, hasn't expired, "
                   "and has the permission Prices: Read." % account)
        refuse("we couldn't ask Paddle about this price. Please try again in a few minutes.")
    if price.get("status") != "active":
        refuse("this price is archived in Paddle, so nobody can buy it.")

    cycle, trial = price.get("billing_cycle") or {}, price.get("trial_period") or {}
    if not interval:
        if cycle:
            refuse("this price is %s. %s needs a one-time price." % (_cycle_text(cycle), "A credit pack" if kind in PACKS
                                                                      else "A sponsorship"))
    elif (cycle.get("interval"), cycle.get("frequency")) != (interval, 1):
        refuse("this price is %s. It must be billed every %s." % (_cycle_text(cycle), interval))
    days = 0
    if trial and kind.endswith("_no_trial"):
        refuse("this price has a free trial. Use the one without a trial.")
    if trial:
        if trial.get("interval") not in TRIAL_UNITS:
            refuse("set the trial in days or weeks in Paddle, so that the website can show it.")
        if trial.get("requires_payment_method") is False or trial.get("unit_price"):
            refuse("the trial must be free and ask for a card, because that is what the website says.")
        days = int(trial["frequency"]) * TRIAL_UNITS[trial["interval"]]
    try:
        amount, currency = int(price["unit_price"]["amount"]), str(price["unit_price"]["currency_code"])
    except (KeyError, TypeError, ValueError):
        refuse("Paddle's answer has no amount. Please try again.")
    if amount <= 0:
        refuse("the amount in Paddle is zero.")
    quantity = price.get("quantity") or {}
    if int(quantity.get("minimum") or 1) > 1:
        refuse("the minimum quantity in Paddle must be 1.")
    if int(quantity.get("maximum") or 1) > 1 and kind not in PACKS:   # packs: each one bought gives its credits
        several.append(name)
    if price.get("unit_price_overrides"):
        warnings.append("%s has other amounts for some countries in Paddle. The website shows everyone %s; Paddle's "
                        "window shows the amount for their country." % (name, paddle.price_label(amount, currency)))
    return {"id": value, "label": paddle.price_label(amount, currency), "amount": amount, "currency": currency,
            "trial_days": days}


def check(form: Dict[str, str], now: Dict[str, Any], fetch: Callable[[str], Dict[str, Any]],
          env: str) -> Tuple[Dict[str, Any], List[str]]:
    """The form of the admin panel as (settings, warnings). Raises
    ValidationError with the form field. An empty ID takes that product off
    sale; its last price stays visible on the home page."""
    ids = {kind: form.get(kind, "").strip() for kind in KINDS}
    for month, year, why in (("month", "year", "Premium is sold with both prices, or not at all."),
                             ("month_no_trial", "year_no_trial", "Returning subscribers need both prices, or neither.")):
        if bool(ids[month]) != bool(ids[year]):
            missing = year if ids[month] else month
            raise ValidationError("%s: enter a price ID too. %s" % (NAMES[missing], why), missing)
    duration = parse_duration("%s %s" % (form.get("duration_n", "").strip(), form.get("duration_unit", "")))
    if not duration:
        raise ValidationError("Enter how long a sponsor's logo stays, for example 5 months.", "duration")
    limit = form.get("sponsor_max", "").strip()
    if not (limit.isascii() and limit.isdigit()) or int(limit) > SPONSOR_MAX_LIMIT:
        raise ValidationError("Enter how many sponsors can be live at once, from 0 (no limit) to %d." % SPONSOR_MAX_LIMIT,
                              "sponsor_max")

    credits: Dict[str, int] = {}
    for pack in PACKS:
        raw = form.get(pack + "_credits", "").strip()
        if not ids[pack]:
            continue
        if not (raw.isascii() and raw.isdigit()) or not 1 <= int(raw) <= MAX_PACK_CREDITS:
            raise ValidationError("%s: enter how many credits it gives, from 1 to %d." % (NAMES[pack], MAX_PACK_CREDITS),
                                  pack + "_credits")
        credits[pack] = int(raw)
        if ids[pack] in [ids[other] for other in KINDS if other != pack]:
            raise ValidationError("%s: this price ID is used twice. Each credit pack needs its own price in Paddle."
                                  % NAMES[pack], pack)

    warnings: List[str] = []
    several: List[str] = []
    new: Dict[str, Any] = {kind: _read(kind, ids[kind], fetch, env, warnings, several) if ids[kind]
                           else dict(NO_PRICE) if kind.endswith("_no_trial")
                           else dict(NO_PRICE, credits=0) if kind in PACKS else dict(now[kind], id="")
                           for kind in KINDS}
    for pack, n in credits.items():
        new[pack]["credits"] = n
    packs = [new[p] for p in PACKS if new[p]["id"]]
    if len({p["currency"] for p in packs}) > 1:
        raise ValidationError("The credit packs must all have the same currency.", PACKS[-1])
    if len({p["credits"] for p in packs}) < len(packs):
        warnings.append("Two credit packs give the same number of credits.")
    if ids["month"]:
        month, year = new["month"], new["year"]
        if month["currency"] != year["currency"]:
            raise ValidationError("The monthly and yearly price must have the same currency.", "year")
        if month["trial_days"] != year["trial_days"]:
            text = ["%d days" % p["trial_days"] if p["trial_days"] else "none" for p in (month, year)]
            raise ValidationError("The trials are different: %s for monthly and %s for yearly. Use two prices with the same "
                                  "trial, because the website shows one." % tuple(text), "year")
        if year["amount"] >= 12 * month["amount"]:
            warnings.append("A year costs as much as twelve months, or more.")
        if ids["month_no_trial"]:
            for kind in ("month", "year"):
                other = new[kind + "_no_trial"]
                if (other["amount"], other["currency"]) != (new[kind]["amount"], new[kind]["currency"]):
                    raise ValidationError("%s costs %s, but the price with the trial costs %s. They must be the same, because the "
                                          "website shows one price." % (NAMES[kind + "_no_trial"], other["label"], new[kind]["label"]),
                                          kind + "_no_trial")
        elif month["trial_days"]:
            warnings.append("There are no prices without a trial, so somebody who cancels and subscribes again gets another "
                            "free trial each time.")
    if several:
        warnings.append("Buyers can change the quantity in Paddle's payment window and pay several times, but they still get "
                        "one Premium or one logo. In Paddle, edit these prices and set the maximum quantity to 1: %s."
                        % "; ".join(several))
    new["sponsor_duration"], new["sponsor_max"] = duration["label"], int(limit)
    return new, warnings
