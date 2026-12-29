"""The overview: the first page after logging in (GET /dashboard).

Totals of everything the account uses (profile views and contact saves, received
contacts, events and guests), the busiest profiles, the next events and the
newest contacts. Views and saves per day, all profiles together, are Premium,
as on the statistics page of one profile.
"""

from flask import Blueprint, render_template

from . import alive, repo
from .auth import current_user, db, login_required
from .contacts import BASIC_SHOWN, _profile_name
from .events import view as event_view
from .profiles import STATS_DAYS, card_view

bp = Blueprint("overview", __name__)


@bp.get("/dashboard")
@login_required
def overview():
    user = current_user()
    premium = user["plan_info"]["premium"]
    cards = [card_view(r) for r in repo.list_profiles(db(), user["id"])]
    events = [event_view(e, user["plan_info"]["event_edits"]) for e in repo.list_events(db(), user["id"])]
    upcoming = sorted((e for e in events if e["state"] != "ended"), key=lambda e: e["starts_at"])
    received = repo.count_received(db(), user["id"])
    newest = [dict(r, profile=_profile_name(r["data"], r["label"])) for r in repo.received_contacts(db(), user["id"], 3, 0)]
    since = repo.daily_stats_since(db())
    days = repo.daily_totals(db(), user["id"], STATS_DAYS) if premium and cards else []
    chart_days = [{"day": d["day"].isoformat(), "views": d["views"] if d["day"] >= since else None,
                   "saves": d["saves"] if d["day"] >= since else None} for d in days]
    totals = {
        "views": sum(c["views"] for c in cards),
        "saves": sum(c["saves"] for c in cards),
        "contacts": received if premium else min(received, BASIC_SHOWN),
        "new_contacts": repo.count_new_received(db(), user["id"], None if premium else BASIC_SHOWN),
        "upcoming": len(upcoming),
        "coming": sum(e["people"] for e in upcoming),
    }
    return render_template("app/overview.html", user=user, premium=premium, cards=cards,
                           top=sorted(cards, key=lambda c: (-c["views"], -c["saves"]))[:5],
                           upcoming=upcoming[:3], newest=newest, totals=totals, days=days, chart_days=chart_days,
                           window=STATS_DAYS, name=user["email"].split("@")[0], animated=alive.owner_totals(user["id"]))
