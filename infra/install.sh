#!/usr/bin/env bash
# QR Contact - one-time VPS setup (Ubuntu / Debian). Run as root:  sudo ./install.sh
#
#  - installs Docker Engine + Compose plugin (if missing)
#  - opens the firewall for SSH, HTTP and HTTPS (if ufw is installed)
#  - creates .env from .env.example (if missing)
#  - creates data/contacts, data/meta and backups/ with the right ownership
#  - installs a daily backup job (/etc/cron.d/qrcontact-backup)
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
INFRA_DIR="$(pwd)"
APP_UID=10001   # the unprivileged user inside the container

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root: sudo ./install.sh" >&2
  exit 1
fi

echo "==> Docker"
if ! command -v docker >/dev/null 2>&1; then
  apt-get update -y
  apt-get install -y ca-certificates curl
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker
docker compose version >/dev/null 2>&1 || { echo "Docker Compose plugin is missing." >&2; exit 1; }
echo "    $(docker --version)"

echo "==> Firewall"
if command -v ufw >/dev/null 2>&1; then
  ufw allow OpenSSH >/dev/null
  ufw allow 80/tcp >/dev/null
  ufw allow 443/tcp >/dev/null
  ufw allow 443/udp >/dev/null
  ufw status | grep -q "Status: active" || echo "    ufw is installed but inactive; rules were added (enable with: ufw enable)"
  echo "    allowed SSH, 80, 443"
else
  echo "    ufw not installed; make sure ports 80 and 443 are open in your provider's firewall"
fi

echo "==> Data directories"
mkdir -p data/contacts data/meta backups
chown -R "$APP_UID:$APP_UID" data
chmod 750 data backups
echo "    $INFRA_DIR/data/contacts  (vCard files)"

echo "==> Daily backup (03:15)"
cat > /etc/cron.d/qrcontact-backup <<CRON
15 3 * * * root $INFRA_DIR/backup.sh >> /var/log/qrcontact-backup.log 2>&1
CRON
chmod 644 /etc/cron.d/qrcontact-backup

echo "==> Configuration"
if [[ ! -f .env ]]; then
  cp .env.example .env
  chmod 600 .env
  echo "    Created .env. Edit it now (DOMAIN, ACME_EMAIL):  nano $INFRA_DIR/.env"
  echo "    Then deploy:  sudo ./deploy.sh"
else
  echo "    .env exists. Deploy with:  sudo ./deploy.sh"
fi
