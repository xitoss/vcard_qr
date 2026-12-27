# Softcard: VPS deployment

This folder is everything the server needs, and it also runs the app on your PC (see [Running on your PC](#running-on-your-pc-windows-macos-linux)). You clone **only this folder** to the VPS. The application itself arrives as a ready-made Docker image from GitHub Container Registry, built and tested by GitHub Actions on every push to `main`.

```
infra/
├── .env.example        settings template → copy to .env
├── docker-compose.yml  app + PostgreSQL + Caddy (automatic HTTPS): the VPS
├── docker-compose.local.yml + .env.local.example   the same app on your PC (see below)
├── Caddyfile           web server / TLS for softcard.online
├── install.sh          one-time server setup
├── deploy.sh           deploy, update or roll back
├── backup.sh           database dump + data/ archive (runs daily)
├── pgdata/             created on the server, never in Git: PostgreSQL (accounts, profiles)
└── data/               created on the server, never in Git: cards from QR Contact 1.x
    ├── contacts/       ← one .vcf file per 1.x card
    └── meta/           ← creation time + hash of each card's delete token
```

## Running on your PC (Windows, macOS, Linux)

The same folder runs a local copy for testing, built from the code in this repository. You need Docker Desktop. Set it up once in Command Prompt:

```cmd
cd /d "d:\Desktop\web project\qrcontact\infra"
copy .env.local.example .env
```

Then, at any time:

| Task | Command (in the `infra` folder) |
|------|---------|
| Start (rebuilds from the current code) | `docker compose up -d` → **http://localhost:18000** |
| Admin panel | **http://admin.localhost:18000** |
| Create the first local admin (once) | `docker compose exec app python -m softcard.manage create-admin` |
| Stop | `docker compose down` (your test accounts and profiles are kept) |
| Stop and wipe all local data | `docker compose down -v` |
| Logs | `docker compose logs -f app` |
| Give a test account Premium | `docker compose exec app python -m softcard.manage set-plan you@example.com premium` |

The local `.env` contains `COMPOSE_FILE=docker-compose.local.yml`, which makes plain `docker compose` use the local stack. That stack has PostgreSQL and the app, with no Caddy, domain or real secrets. The VPS has its own `.env` from `.env.example`, so it always uses `docker-compose.yml`. `deploy.sh` refuses to run with the local `.env`.

To test with a real phone on the same Wi-Fi, open `http://<your PC's IPv4 from ipconfig>:18000` on the PC and create profiles there. Their QR codes then point at your PC.

## Requirements

- A VPS running Ubuntu 22.04/24.04 or Debian 12, x86-64 or ARM64, with at least 512 MB RAM and root/sudo access.
- The domain `softcard.online` with DNS records pointing to the VPS:

  | Type | Name | Value |
  |------|------|-------|
  | A | `@` | your VPS IPv4 address |
  | A | `www` | your VPS IPv4 address |
  | AAAA | `@`, `www` | your VPS IPv6 address (optional) |

- Ports **80** and **443** open, and not used by another web server on the VPS (see [Troubleshooting](#troubleshooting)).

## One-time setup

### 1. Make the Docker image public (once, on GitHub)

The first successful run of the **CI/CD** workflow publishes the image `ghcr.io/xitoss/qr-contact`. GitHub creates new packages as **private**, so the VPS can't download it until you change that:

1. On GitHub, open your profile → **Packages** → **qr-contact** → **Package settings**.
2. Under **Danger Zone**, choose **Change visibility → Public**.

If you'd rather keep the image private, log the VPS in instead. Create a classic personal access token with only the `read:packages` scope, then run:

```bash
echo YOUR_TOKEN | sudo docker login ghcr.io -u xitoss --password-stdin
```

### 2. Clone only the `infra` folder

```bash
sudo apt-get update && sudo apt-get install -y git curl
sudo git clone --depth 1 --filter=blob:none --no-checkout https://github.com/xitoss/vcard_qr.git /opt/qrcontact
cd /opt/qrcontact
sudo git sparse-checkout set --no-cone /infra/
sudo git checkout main
cd infra
```

### 3. Install

```bash
sudo ./install.sh
```

This script:

- installs Docker, if it's missing;
- opens ports 22, 80 and 443 in `ufw`, if `ufw` is installed;
- creates `data/contacts/`, `data/meta/` and `backups/`;
- installs a daily backup at 03:15;
- creates `.env`.

### 4. Configure

```bash
sudo nano .env
```

Set at least:

```ini
DOMAIN=softcard.online
ACME_EMAIL=your-real-email@example.com   # Let's Encrypt certificate notices
APP_VERSION=2.0.1                        # a release number from GitHub, or "latest"
```

Also add a DNS **A record for `admin`** (admin.softcard.online) pointing to the server, for the admin panel. Caddy gets its certificate automatically. Admin credentials do not go in `.env`.

Leave `SECRET_KEY` and `POSTGRES_PASSWORD` empty: `deploy.sh` generates strong random values on the first run and saves them in `.env`. Set `SUPPORT_EMAIL` to the address users write to for support, privacy requests and appeals. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` and `MAIL_FROM` from your mail provider: new accounts confirm their email with a code, and password resets are sent by email. For **Continue with Google**, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, and add `https://<DOMAIN>/auth/google/callback` as an *Authorised redirect URI* of the OAuth client in the Google Cloud console. Optional settings are `UPGRADE_URL` (where the "Upgrade to Premium" button points) and the profile limits per plan. For the **Google Wallet** card, set `GOOGLE_WALLET_ISSUER_ID`, `GOOGLE_WALLET_KEY` and `GOOGLE_WALLET_ONLY` as described in [docs/google_wallet.md](../docs/google_wallet.md).

### 5. Deploy

```bash
sudo ./deploy.sh
```

Caddy obtains the HTTPS certificate automatically. On the first deployment the script then asks for the **first admin's email and password** (the password is hidden while you type, and at least 10 characters). It is stored only as a hash in the database. Later deployments see that an admin exists and skip the question. When the script finishes, **https://softcard.online** is live.

To check from any machine (this creates one test card and deletes it again):

```bash
python3 tests/smoke_test.py https://softcard.online   # run from a full clone of the repository
```

## Upgrading a 1.x server to 2.x

Version 2 adds PostgreSQL, accounts and dynamic profiles. Existing 1.x cards (`/c/<id>`) keep working unchanged, so printed QR codes stay valid. New anonymous cards can no longer be created: visitors use the Quick vCard page or an account instead.

```bash
cd /opt/qrcontact && sudo git pull          # new docker-compose.yml, scripts, .env.example
cd infra
sudo ./backup.sh || sudo tar -czf backups/before-2.0.tar.gz data   # safety copy of the 1.x cards
sudo ./deploy.sh 2.0.<build>                # generates SECRET_KEY + POSTGRES_PASSWORD, starts PostgreSQL
```

`deploy.sh` appends the two secrets to your existing `.env`. Nothing else needs to change. The app creates its tables on first start.

## Administration

The admin panel is at **https://admin.softcard.online** (admin.&lt;DOMAIN&gt;). There is no link to it on the site; type the address in. Log in with the admin you created during the first `deploy.sh`. Each admin has one of three roles:

| Role | Can |
|------|-----|
| **Manager** | everything: manage users, set the prices and ads, send emails to all users, add admins, change their roles, remove them |
| **Editor** | manage users (plans, suspend, reactivate, delete) and sponsors (add, hide, delete), but not admins |
| **Viewer** | see users, profiles and statistics only |

Admins created on the server (`deploy.sh`, `create-admin.sh`) are always managers. Managers add the others under **Settings > Admins** and choose their role there. Nobody can change their own role, and the last manager can never be demoted or removed. Each admin changes their own password under **My account**.

**Forgot the admin password?** On the server, run:

```bash
cd /opt/qrcontact/infra
sudo ./create-admin.sh
```

It lists the current admins and asks for a new admin's email and password. Every admin has full access, so you can log in with the new account and remove the old one under **Settings > Admins**.

Changing an account's plan: upgrading gives all of its profiles the premium features. Moving it back to Basic keeps its existing profiles exactly as they are, premium content included and still editable. Only new profiles are Basic.

Command-line equivalents:

| Task | Command |
|------|---------|
| List accounts | `sudo docker compose exec app python -m softcard.manage users` |
| Give an account Premium | `sudo docker compose exec app python -m softcard.manage set-plan someone@company.com premium` |
| Back to Basic | `sudo docker compose exec app python -m softcard.manage set-plan someone@company.com free` |
| Add an admin (also the way back in if you forget your password) | `sudo ./create-admin.sh` |
| Reset an admin password (locked out) | `sudo docker compose exec app python -m softcard.manage admin-password you@company.com` |
| Database shell | `sudo docker compose exec db psql -U qrcontact qrcontact` |

## Everyday operations

All commands are run in `/opt/qrcontact/infra`.

| Task | Command |
|------|---------|
| Deploy a new release | `sudo ./deploy.sh 2.0.8` (version from the GitHub *Releases* page) |
| Always follow the newest build | `sudo ./deploy.sh latest` (later: `sudo ./deploy.sh` pulls the newest `latest`) |
| Roll back | `sudo ./deploy.sh 2.0.7` |
| Status | `sudo docker compose ps` |
| Logs | `sudo docker compose logs -f app` · `sudo docker compose logs -f caddy` |
| Running version | `curl -s https://softcard.online/healthz` |
| Restart | `sudo docker compose restart` |
| Stop | `sudo docker compose down` (data in `data/` is kept) |
| Update these infra files | `cd /opt/qrcontact && sudo git pull` |
| Manual backup | `sudo ./backup.sh` (also runs daily and before every deployment) → `backups/qrcontact-db-*.dump` and `backups/qrcontact-data-*.tar.gz` |
| Restore the database | See [Restoring the database](#restoring-the-database) |
| Restore 1.x cards | `sudo tar -xzf backups/qrcontact-data-XXXX.tar.gz` |
| Remove a 1.x card (admin) | `sudo rm data/contacts/<id>.vcf data/meta/<id>.json` |

### Backups

`backup.sh` runs every day at 03:15, and `deploy.sh` runs it before each update. If that backup fails, nothing is deployed (`sudo SKIP_BACKUP=1 ./deploy.sh` deploys anyway). Backups are kept on the server for 30 days.

**Copy them to another place**, or losing the server loses the backups too. [rclone](https://rclone.org) supports most storage services (Backblaze B2, Amazon S3, Google Drive, another server over SFTP):

1. `sudo apt install rclone`
2. `sudo rclone config` and follow the questions to add your storage. Use `sudo`: the daily job runs as root.
3. In `.env`: `BACKUP_REMOTE=<the name you chose>:softcard-backups`
4. `sudo ./backup.sh`. It should end with "backups copied to ...".

The backups contain your users' personal data and password hashes, so use a private location that only you can open. An rclone "crypt" remote also encrypts them. Files are never deleted from the remote: set an expiry rule in your storage service. Results of the daily job are in `/var/log/qrcontact-backup.log`.

### Restoring the database

This **replaces everything** in the database with the backup: accounts, profiles and payments recorded after it are lost. Run `sudo ./backup.sh --local` first if the database still works.

```bash
cd /opt/qrcontact/infra
ls -l backups/                                   # choose a backup
sudo docker compose stop app
sudo docker compose exec -T db dropdb -U qrcontact --force qrcontact
sudo docker compose exec -T db createdb -U qrcontact qrcontact
sudo docker compose exec -T db pg_restore -U qrcontact -d qrcontact < backups/qrcontact-db-XXXX.dump
sudo docker compose start app
```

The database is recreated because restoring over an existing one leaves behind tables that a newer version added, and the next update then fails.

**When an update goes wrong**, going back with `deploy.sh <old version>` does not undo database changes. Restore the backup made just before the update as above, but replace the last command with `sudo SKIP_BACKUP=1 ./deploy.sh <old version>`.

## Payments (Paddle) maintenance

Setting Paddle up for the first time, or starting over? Follow the [step-by-step Paddle guide](../docs/pg_instructions.md). This section is the short reference.

Premium is sold through Paddle Billing. Four settings in `.env` connect the site to Paddle. Leave them all empty to switch payments off: the site then shows prices but no checkout.

| Setting | What it is | Where to get it (live dashboard: vendors.paddle.com) | Expires? |
|---|---|---|---|
| `PADDLE_ENV` | `production` on the VPS (`sandbox` only for testing on your PC) | | |
| `PADDLE_CLIENT_TOKEN` | Opens the checkout in the browser. Public, starts with `live_` | My account > Settings > Authentication > Client-side tokens | No |
| `PADDLE_API_KEY` | Lets the site call Paddle: the "Manage subscription" button, reading prices in the admin panel, checking payments, and cancelling a subscription when its account is deleted. Secret, starts with `pdl_live_` | My account > Settings > Authentication > API keys (shown **once**, copy it straight away) | **Yes**, if you set an expiry |
| `PADDLE_WEBHOOK_SECRET` | Proves that a notification really came from Paddle. Secret, starts with `pdl_ntfset_` | Events > Notifications > the Softcard destination | No |

**Prices** are set in the admin panel, under **Settings > Prices** (managers only): paste the `pri_...` ID of a price, and the amount, billing period and trial are read from Paddle. No deployment is needed. The page also sets how long a sponsor's logo stays and how many sponsors can be live at once, and keeps a history.

In Paddle, a free trial belongs to the price. So that nobody can cancel and start another trial, create the monthly and yearly price a second time **without** a trial, and set them on the same page. Accounts that have had a subscription before are sold those.

Servers set up before this page existed have prices in `.env` (`PADDLE_PRICE_*`, `PREMIUM_*`, `PADDLE_SPONSOR`, `SPONSOR_*`). They are used until the first save in the admin panel, and never after it. The sandbox and live accounts keep separate prices.

After changing any of these, run `sudo ./deploy.sh` (`docker compose restart` does not reload `.env`).

### Sponsorship (one-time payments)

The `/sponsor` page sells a one-time sponsorship that shows the buyer's logo on the home page.

Set its price (a **one-time** price), the duration and the number of sponsors in the admin panel, under **Settings > Prices**. When every spot is in use, the footer link reads "Meet our sponsors" and `/sponsor` shows the sponsors instead of the form.

The page needs `PADDLE_CLIENT_TOKEN` too; without these settings it shows "isn't available yet". The webhook destination must include the **`transaction.completed`** event (add it to the existing destination: Events > Notifications > edit). A sponsor appears on the home page as soon as Paddle confirms the payment. In the admin panel, **Sponsors** lists them; **Hide** removes a logo from the home page (payments are not refunded). Editors and managers can also **add a sponsor** by hand there (name, logo, website, email and how long), for a sponsorship arranged outside the website; it goes live at once and counts toward the number of sponsors at once.

### Renew the API key (before it expires)

The API key and the webhook secret are independent: replacing the API key does **not** change the webhook secret or the notification destination.

1. Paddle > My account > Settings > Authentication > **New API key**. Permissions: write access to **customer portal sessions**, **subscriptions** and **customers** (receipts follow a changed email address), and read access to **prices** (for the Prices page in the admin panel) and **transactions** (for the payments check). Copy the `pdl_live_...` key.
2. On the VPS: `sudo nano .env` and replace the value of `PADDLE_API_KEY=`.
3. `sudo ./deploy.sh`.
4. Test: log in with a subscribed account, Account > **Manage subscription** should open Paddle's portal.
5. Revoke the old key in Paddle.

Set a calendar reminder a week before the key's expiry date. If it expires anyway, checkout, payments and webhooks keep working; only "Manage subscription" fails, and deleting an account that has an active subscription is refused (so nobody is billed for a deleted account) until the key is replaced.

### The webhook destination (one time)

Paddle tells the site about new, renewed, cancelled and failed subscriptions by sending notifications to `https://softcard.online/api/paddle/webhook`. The destination is created **once** and then left alone.

- **Create it:** Events > Notifications > **New destination**. Type: webhook (URL). URL: `https://softcard.online/api/paddle/webhook`. Events: `subscription.created`, `subscription.updated`, `subscription.activated`, `subscription.trialing`, `subscription.past_due`, `subscription.paused`, `subscription.resumed`, `subscription.canceled`, `transaction.completed` (sponsorships, credit packs and the income in **Analytics**), and `adjustment.created` and `adjustment.updated` (refunds: they mark the payment refunded in Analytics and take back credits earned through it by an inviter). Save and put its secret key in `PADDLE_WEBHOOK_SECRET`.
- **You only need a new secret** if you delete the destination or rotate its secret in Paddle. Then update `PADDLE_WEBHOOK_SECRET` and run `sudo ./deploy.sh`.
- **Never delete the destination, the product or its prices** while people are subscribed: renewals and cancellations would stop reaching the site.

If the dashboard has no Notifications page, the destination can be created through the API instead (needs an API key with write access to notification settings). In PowerShell on your PC:

```powershell
$key = "pdl_live_..."   # paste here, never in chat or Git
$body = @{ description = "Softcard production"; type = "url"; api_version = 1
  destination = "https://softcard.online/api/paddle/webhook"
  subscribed_events = @("subscription.created","subscription.updated","subscription.activated","subscription.trialing",
                        "subscription.past_due","subscription.paused","subscription.resumed","subscription.canceled",
                        "transaction.completed","adjustment.created","adjustment.updated") } | ConvertTo-Json
$r = Invoke-RestMethod -Method Post -Uri "https://api.paddle.com/notification-settings" `
  -Headers @{ Authorization = "Bearer $key" } -ContentType "application/json" -Body $body
"Webhook secret: " + $r.data.endpoint_secret_key
```

### Checking that payments work

| Symptom | Check |
|---|---|
| Checkout says "Something went wrong" | Checkout > Checkout settings > **Default payment link** must be set (`https://softcard.online/checkout`); the token and price IDs must be from the same environment (all live or all sandbox) |
| Paid, but the account stays Basic | Admin panel > **Prices** > **Check payments now** corrects it (this also happens by itself once a day). To find the cause: `sudo docker compose logs app \| grep -i paddle`: no lines means the notification did not arrive (wrong destination URL); "invalid signature" means `PADDLE_WEBHOOK_SECRET` is wrong. Paddle retries failed notifications, and they can be resent from the destination's logs |
| "Manage subscription" fails | `PADDLE_API_KEY` is missing, expired or lacks the customer portal permission |
| Sponsor paid, but no logo on the home page | The destination is missing the `transaction.completed` event, or a price was bought that was never set in the admin panel. `sudo docker compose logs app \| grep -i sponsor` |

A user's subscription (status, monthly/yearly, renewal date, Paddle ID) is shown on their page in the admin panel. **Complimentary** Premium there gives Premium without payment and is independent of subscriptions.

## Release flow

1. Push to `main`. GitHub Actions runs the unit tests, builds the image, starts it and runs a smoke test.
2. If everything passes, it publishes `ghcr.io/xitoss/qr-contact` with these tags:
   - `2.0.<build>` (for example `2.0.8`)
   - `2.0` and `2` (follow that line)
   - `latest`
   - `sha-<commit>`

   It also creates a GitHub release `v2.0.<build>`.
3. On the VPS: `sudo ./deploy.sh 2.0.<build>`.

To start a new version line, change the `VERSION` file in the repository, for example to `2.1` or `3.0`.

## Moving cards from the old GitHub Pages version

Cards made with the GitHub Pages version can be served by the new server under the same ID:

```bash
cd /opt/qrcontact/infra
for id in 9ed767eef9 5e77eb7cf8; do
  sudo curl -fsSL -o data/contacts/$id.vcf https://xitoss.github.io/vcard_qr/contacts/$id.vcf
done
sudo chown 10001:10001 data/contacts/*.vcf
```

They're then available at `https://softcard.online/c/9ed767eef9`. Old printed QR codes still point to `xitoss.github.io`, so create new QR codes for these links. Imported cards have no delete link, so remove them by hand if needed.

## Cloudflare

Cloudflare can sit in front of the server (DNS record with the orange cloud, "Proxied"). Visitors then reach the server through Cloudflare's addresses, and the app would see those instead of the visitors' own. That matters for its limits on logins, sign-ups and codes, which count per visitor address: everyone behind one Cloudflare address would share one limit.

The `Caddyfile` takes care of it. From Cloudflare's addresses only, Caddy believes the `CF-Connecting-IP` header, which holds the visitor's address, and passes it to the app as `X-Forwarded-For`. From anywhere else, both headers are ignored, so they can't be faked. With the grey cloud (no proxy), nothing changes.

The Cloudflare dashboard settings, what Cloudflare may cache and how to check it are in [docs/cloudflare-setup.md](../docs/cloudflare-setup.md).

**Check it** (orange cloud): log in to the admin panel, then

```bash
sudo docker compose logs app | grep "logged in from" | tail -1
```

It must show your own address (compare with https://www.cloudflare.com/cdn-cgi/trace, the `ip=` line), not one of Cloudflare's.

**Cloudflare's addresses** are listed in the `Caddyfile` (`trusted_proxies`). They change rarely: compare them now and then with https://www.cloudflare.com/ips/. After editing the list, run `sudo ./deploy.sh`: it sees that the `Caddyfile` changed, checks it and restarts Caddy with it. Without a deployment: `sudo docker compose up -d --force-recreate caddy`. A plain `caddy reload` isn't enough after `git pull`, because the running container keeps seeing the old file.

## Security notes

- The app container runs as an unprivileged user, with a read-only filesystem, all Linux capabilities dropped and `no-new-privileges`. Only Caddy is reachable from the internet.
- Caddy terminates HTTPS (HSTS enabled) and limits request bodies to 2 MB (the app itself accepts at most 1 MB). The app rate-limits registrations and logins per visitor IP.
- PostgreSQL is not published on any port. Only the app reaches it, over the private Compose network. `.env` (with the generated secrets) is `chmod 600`.
- Every submission is validated, and every photo is decoded and re-encoded on the server. Re-encoding removes EXIF/GPS metadata. File names are random and files are never overwritten.
- `.env`, `data/`, `pgdata/` and `backups/` are ignored by Git, so `git pull` never touches them.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `deploy.sh`: "denied" / "unauthorized" when pulling | The package is private: see setup step 1. |
| `deploy.sh`: "manifest unknown" | That version doesn't exist. Check the GitHub *Releases* page, or use `latest`. |
| Site not reachable / certificate errors | Check DNS (`dig +short softcard.online` must show the VPS IP), that ports 80/443 are open in the provider firewall, and `sudo docker compose logs caddy`. |
| "port is already allocated" | Another web server (nginx/Apache) uses ports 80/443. Stop it (`sudo systemctl disable --now nginx`), or remove the `caddy` service from `docker-compose.yml`, publish the app port (`ports: ["127.0.0.1:8000:8000"]`) and proxy `softcard.online` to it from your existing server. |
| App unhealthy after deploy | `sudo docker compose logs app`. A common cause is wrong ownership of `data/`: `sudo chown -R 10001:10001 data`. |
| "Too many new accounts / login attempts" | The per-IP rate limit was reached. Raise `REGISTER_RATE_PER_HOUR` or `LOGIN_RATE_PER_15MIN` in `.env` and redeploy. |
| App unhealthy, logs mention the database | `sudo docker compose logs db`. If `POSTGRES_PASSWORD` was changed in `.env` after the database was created, put the original value back: PostgreSQL only reads it on first start. |
