# QR Contact: VPS deployment

This folder is everything the server needs. You clone **only this folder** to the VPS. The application itself arrives as a ready-made Docker image from GitHub Container Registry, built and tested by GitHub Actions on every push to `main`.

```
infra/
├── .env.example        settings template → copy to .env
├── docker-compose.yml  app + Caddy (automatic HTTPS)
├── Caddyfile           web server / TLS for qrcontact.top
├── install.sh          one-time server setup
├── deploy.sh           deploy, update or roll back
├── backup.sh           backup of data/ (runs daily)
└── data/               created on the server, never in Git
    ├── contacts/       ← one .vcf file per card
    └── meta/           ← creation time + hash of each card's delete token
```

## Requirements

- A VPS running Ubuntu 22.04/24.04 or Debian 12, x86-64 or ARM64, with at least 512 MB RAM and root/sudo access.
- The domain `qrcontact.top` with DNS records pointing to the VPS:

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
DOMAIN=qrcontact.top
ACME_EMAIL=your-real-email@example.com   # Let's Encrypt certificate notices
APP_VERSION=1.0.1                        # a release number from GitHub, or "latest"
```

### 5. Deploy

```bash
sudo ./deploy.sh
```

Caddy obtains the HTTPS certificate automatically. When the script finishes, **https://qrcontact.top** is live.

To check from any machine (this creates one test card and deletes it again):

```bash
python3 tests/smoke_test.py https://qrcontact.top   # run from a full clone of the repository
```

## Everyday operations

All commands are run in `/opt/qrcontact/infra`.

| Task | Command |
|------|---------|
| Deploy a new release | `sudo ./deploy.sh 1.0.8` (version from the GitHub *Releases* page) |
| Always follow the newest build | `sudo ./deploy.sh latest` (later: `sudo ./deploy.sh` pulls the newest `latest`) |
| Roll back | `sudo ./deploy.sh 1.0.7` |
| Status | `sudo docker compose ps` |
| Logs | `sudo docker compose logs -f app` · `sudo docker compose logs -f caddy` |
| Running version | `curl -s https://qrcontact.top/healthz` |
| Restart | `sudo docker compose restart` |
| Stop | `sudo docker compose down` (data in `data/` is kept) |
| Update these infra files | `cd /opt/qrcontact && sudo git pull` |
| Manual backup | `sudo ./backup.sh` → `backups/qrcontact-data-*.tar.gz` |
| Restore a backup | `sudo docker compose down && sudo tar -xzf backups/qrcontact-data-XXXX.tar.gz && sudo ./deploy.sh` |
| Remove a card (admin) | `sudo rm data/contacts/<id>.vcf data/meta/<id>.json` |
| Count cards | `ls data/contacts | wc -l` |

Copy `backups/` off the server regularly (for example with `rsync` or your provider's snapshots).

## Release flow

1. Push to `main`. GitHub Actions runs the unit tests, builds the image, starts it and runs a smoke test.
2. If everything passes, it publishes `ghcr.io/xitoss/qr-contact` with these tags:
   - `1.0.<build>` (for example `1.0.8`)
   - `1.0` and `1` (follow that line)
   - `latest`
   - `sha-<commit>`

   It also creates a GitHub release `v1.0.<build>`.
3. On the VPS: `sudo ./deploy.sh 1.0.<build>`.

To start a new version line, change the `VERSION` file in the repository, for example to `1.1` or `2.0`.

## Moving cards from the old GitHub Pages version

Cards made with the GitHub Pages version can be served by the new server under the same ID:

```bash
cd /opt/qrcontact/infra
for id in 9ed767eef9 5e77eb7cf8; do
  sudo curl -fsSL -o data/contacts/$id.vcf https://xitoss.github.io/vcard_qr/contacts/$id.vcf
done
sudo chown 10001:10001 data/contacts/*.vcf
```

They're then available at `https://qrcontact.top/c/9ed767eef9`. Old printed QR codes still point to `xitoss.github.io`, so create new QR codes for these links. Imported cards have no delete link, so remove them by hand if needed.

## Security notes

- The app container runs as an unprivileged user, with a read-only filesystem, all Linux capabilities dropped and `no-new-privileges`. Only Caddy is reachable from the internet.
- Caddy terminates HTTPS (HSTS enabled) and limits request bodies to 1 MB. The app limits each visitor IP to `RATE_LIMIT_PER_HOUR` new cards and rejects bot submissions caught by a hidden form field.
- Every submission is validated, and every photo is decoded and re-encoded on the server. Re-encoding removes EXIF/GPS metadata. File names are random and files are never overwritten.
- `.env`, `data/` and `backups/` are ignored by Git, so `git pull` never touches them.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `deploy.sh`: "denied" / "unauthorized" when pulling | The package is private: see setup step 1. |
| `deploy.sh`: "manifest unknown" | That version doesn't exist. Check the GitHub *Releases* page, or use `latest`. |
| Site not reachable / certificate errors | Check DNS (`dig +short qrcontact.top` must show the VPS IP), that ports 80/443 are open in the provider firewall, and `sudo docker compose logs caddy`. |
| "port is already allocated" | Another web server (nginx/Apache) uses ports 80/443. Stop it (`sudo systemctl disable --now nginx`), or remove the `caddy` service from `docker-compose.yml`, publish the app port (`ports: ["127.0.0.1:8000:8000"]`) and proxy `qrcontact.top` to it from your existing server. |
| App unhealthy after deploy | `sudo docker compose logs app`. A common cause is wrong ownership of `data/`: `sudo chown -R 10001:10001 data`. |
| "Too many cards created from your network" | The rate limit was reached. Raise `RATE_LIMIT_PER_HOUR` in `.env` and redeploy. |
