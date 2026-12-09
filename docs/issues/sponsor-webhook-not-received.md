# Sponsor payment completes, but the sponsor stays "Unpaid"

Status: **open, under investigation**. Found on production on 9 December 2026. The affected sponsor was activated by hand; the root cause is not confirmed yet.

## What happened

A sponsor checkout on `/sponsor` used a 100% discount code. The total was $0.00, and Paddle did not ask for card details.

- **In Paddle:** transaction `txn_01m9dqg097gtk7txbv6755xrte` is `completed`, a one-time transaction, with payment method "unknown".
- **In Paddle's notification log:** no notification exists for this transaction.
- **In the app:** the sponsor stayed "Unpaid" in the admin panel. The logo never appeared on the home page.
- **App logs:** the sponsor page polled `GET /api/sponsors/<token>` until it gave up. No `POST /api/paddle/webhook` arrived.

The premium flow on `/account`, including a $0 first cycle with a 100% discount, works normally.

## What was checked

These were checked with the live API key from inside the production container (2026-12-09).

| Check | Result |
|---|---|
| Transaction status | `completed`, origin `web`, grand total `0` |
| Transaction items | the price is `PADDLE_SPONSOR` (correct) |
| `custom_data` | contains `sponsor_token` (correct) |
| Notification destination `https://softcard.online/api/paddle/webhook` | active, usage `platform` |
| Is that destination subscribed to `transaction.completed`, according to the API? | **No** (`subscribed_events` doesn't include it) |
| Notifications that exist for the transaction | **0** |

**The contradiction still to explain:** the destination's edit screen in the dashboard shows every event ticked, because it was created with "All". The API says `transaction.completed` is not subscribed. The `subscription.*` events are subscribed, which is why premium works.

## How the code works (no bug found so far)

- **Checkout:** [`softcard/web/assets/js/sponsor.js`](../../softcard/web/assets/js/sponsor.js)
  - `POST /api/sponsors` stores a pending sponsor and returns a random token.
  - The Paddle.js overlay opens with `customData: { sponsor_token }`.
  - `checkout.completed` only starts polling. It does not activate anything.
- **Webhook:** `paddle_webhook` in [`softcard/billing.py`](../../softcard/billing.py)
  - It verifies the signature.
  - `transaction.completed` goes to `sponsors.handle_transaction`.
  - `subscription.*` events go to the premium logic.
  - Everything else is answered with "ignored".
- **Activation:** `handle_transaction` in [`softcard/sponsors.py`](../../softcard/sponsors.py)
  - It reads `custom_data.sponsor_token` and checks that the items include `PADDLE_SPONSOR`.
  - It then calls `repo.activate_sponsor`, which de-duplicates the event and sets `status='active'`, the transaction ID and the dates.
- **Amounts:** nothing reads amounts, totals or payment methods, so a $0 transaction is handled like any other.
- **Clean-up:** unpaid sponsor rows older than a day are deleted the next time someone submits the sponsor form (`repo.create_sponsor`). A webhook that arrives very late can therefore find no row (`unknown-sponsor`).

## Open questions for the investigation

1. Why does the API report `transaction.completed` as not subscribed when the dashboard shows it ticked?
   - Does re-ticking the event (or "All") and saving fix it?
   - After saving, the check script below should show `transaction.completed: True`.
2. Does Paddle send `transaction.completed` (and `transaction.paid`) for a **$0 one-time** transaction once the destination is subscribed?
   - Test with a 100% discount and with a normal sandbox card.
3. Were other notifications (`transaction.created`, `transaction.updated`) also missing for this transaction?
   - If so, transaction events as a whole were not subscribed, not just this one.
4. Is this specific to the live account? The sandbox destination was also missing `transaction.completed`; that was found during local testing.

## Possible solutions

**A. Configuration only.** Make the destination really subscribe to `transaction.completed`, and check it through the API, not the dashboard. No code change. This doesn't help if Paddle skips the event for $0 transactions, and nothing would show if the setting were ever lost again.

**B. Confirm from the browser (recommended safeguard).**
- On `checkout.completed`, `sponsor.js` sends the event's `transaction_id` to a new endpoint, for example `POST /api/sponsors/<token>/confirm`.
- The server fetches that transaction from the Paddle API (`GET /transactions/{id}`) and checks:
  - its status is `completed` or `paid`;
  - `custom_data.sponsor_token` matches;
  - its items include `PADDLE_SPONSOR`.
- If all checks pass, the server activates the sponsor through `repo.activate_sponsor`, with an event ID such as `confirm-<txn>`.

This works without any webhook, and the webhook remains a second path; duplicates are already handled. It needs `PADDLE_API_KEY`, which is already used for the customer portal.

**C. "Mark as paid" in the admin panel.**
- An "Unpaid" row gets a field for a Paddle transaction ID.
- The server verifies it the same way as in B, then activates the sponsor.

This replaces the one-off command below.

**D. Keep unpaid rows longer** (for example 7 days instead of 1), so a late or replayed webhook still finds its row.

**E. Optional monitoring.** Log a warning, or show it in the admin panel, when a sponsor's checkout completed in the browser but the sponsor is still unpaid after a few minutes.

The planned order is A first, then B and C, which are small and share the same verification code.

## Useful commands (on the VPS, in `/opt/qrcontact/infra`)

**Check the transaction, the destination and its notifications (read-only).** Replace `TXN` with the transaction ID.

```bash
sudo docker compose exec -T app python - <<'EOF'
import os, json, urllib.request as u, urllib.error as ue
env = os.environ.get("PADDLE_ENV")
base = "https://api.paddle.com" if env == "production" else "https://sandbox-api.paddle.com"
key = os.environ["PADDLE_API_KEY"]
def get(p):
    r = u.Request(base + p, headers={"Authorization": "Bearer " + key})
    try: return json.load(u.urlopen(r, timeout=20))
    except ue.HTTPError as e: return {"http": e.code, "body": e.read().decode()[:300]}
TXN = "txn_..."
d = get("/transactions/" + TXN).get("data")
if d:
    print("txn:", d["status"], "| total:", d["details"]["totals"]["grand_total"],
          "| is sponsor price:", [i["price"]["id"] == os.environ.get("PADDLE_SPONSOR") for i in d["items"]],
          "| custom_data keys:", list(d.get("custom_data") or {}))
for s in get("/notification-settings").get("data", []):
    print("destination:", s["destination"], "| active:", s["active"], "| usage:", s.get("traffic_source"),
          "| transaction.completed:", any(e["name"] == "transaction.completed" for e in s["subscribed_events"]))
n = get("/notifications?filter=" + TXN + "&per_page=50")
print("notifications:", len(n["data"]) if "data" in n else n)
for x in n.get("data", []):
    print("  ", x["type"], x["status"], "| attempts:", x.get("times_attempted"))
EOF
sudo docker compose logs --since 96h app | grep -iE "paddle|sponsor|webhook" | tail -30
```

**Activate a sponsor from a completed transaction.** This writes to the database. It is the workaround used on 2026-12-09, and it printed `ok`.

```bash
sudo docker compose exec -T -w /app -e PYTHONPATH=/app app python - <<'EOF'
import os, json, urllib.request as u
from softcard import create_app, sponsors
TXN = "txn_..."
r = u.Request("https://api.paddle.com/transactions/" + TXN,
              headers={"Authorization": "Bearer " + os.environ["PADDLE_API_KEY"]})
t = json.load(u.urlopen(r, timeout=20))["data"]
with create_app().test_request_context():
    print(sponsors.handle_transaction("manual-" + TXN, "transaction.completed", t))
EOF
```

It prints one of these:
- `ok`: activated;
- `already-active`: nothing to do;
- `unknown-sponsor`: the unpaid row is gone, so add the sponsor by hand in the admin panel;
- `wrong-price`: the transaction isn't a sponsorship at the current price.
