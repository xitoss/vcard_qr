#!/usr/bin/env bash
# QR Contact - create an admin account from the terminal.
#
#   sudo ./create-admin.sh
#
# Asks for an email and a password (hidden while typing, at least 10
# characters) and creates a MANAGER: full access, including adding admins,
# changing their roles and removing them. So this is also the way back in if
# you forget your password: create a new manager, log in at
# https://admin.<DOMAIN>, then remove the old account under "Admins". The password is stored only as a hash in the
# database, never in a file.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

if [[ ! -f .env ]]; then
  echo "Missing .env. Run this in the infra folder of an installed QR Contact." >&2
  exit 1
fi
if [[ ! -t 0 ]]; then
  echo "Run this in an interactive terminal: it asks for the email and password." >&2
  exit 1
fi
if [[ -z "$(docker compose ps -q --status running app 2>/dev/null)" ]]; then
  echo "The app is not running. Start it first: sudo ./deploy.sh" >&2
  exit 1
fi

echo "==> Current admins:"
docker compose exec -T app python -m qrcontact.manage admins | sed 's/^/    /' || true
echo
echo "==> New admin account (role: manager)"
docker compose exec app python -m qrcontact.manage create-admin

domain="$(grep -E '^DOMAIN=' .env | cut -d= -f2- || true)"
if [[ -n "$domain" ]]; then
  echo "==> Log in at https://admin.$domain"
fi
