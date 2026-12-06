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

Leave `SECRET_KEY` and `POSTGRES_PASSWORD` empty: `deploy.sh` generates strong random values on the first run and saves them in `.env`. Set `SUPPORT_EMAIL` to the address users write to for support, privacy requests and appeals. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` and `MAIL_FROM` from your mail provider: new accounts confirm their email with a code, and password resets are sent by email. For **Continue with Google**, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, and add `https://<DOMAIN>/auth/google/callback` as an *Authorised redirect URI* of the OAuth client in the Google Cloud console. Optional settings are `UPGRADE_URL` (where the "Upgrade to Premium" button points) and the profile limits per plan.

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
| **Manager** | everything: manage users, add admins, change their roles, remove them |
| **Editor** | manage users (plans, suspend, reactivate, delete), but not admins |
| **Viewer** | see users, profiles and statistics only |

Admins created on the server (`deploy.sh`, `create-admin.sh`) are always managers. Managers add the others under **Admins** and choose their role there. Nobody can change their own role, and the last manager can never be demoted or removed. Each admin changes their own password under **My account**.

**Forgot the admin password?** On the server, run:

```bash
cd /opt/qrcontact/infra
sudo ./create-admin.sh
```

It lists the current admins and asks for a new admin's email and password. Every admin has full access, so you can log in with the new account and remove the old one under **Admins**.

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
| Manual backup | `sudo ./backup.sh` → `backups/qrcontact-db-*.dump` and `backups/qrcontact-data-*.tar.gz` |
| Restore the database | `sudo docker compose exec -T db pg_restore -U qrcontact -d qrcontact --clean --if-exists < backups/qrcontact-db-XXXX.dump` |
| Restore 1.x cards | `sudo tar -xzf backups/qrcontact-data-XXXX.tar.gz` |
| Remove a 1.x card (admin) | `sudo rm data/contacts/<id>.vcf data/meta/<id>.json` |

Copy `backups/` off the server regularly (for example with `rsync` or your provider's snapshots).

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
