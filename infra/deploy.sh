#!/usr/bin/env bash
# Softcard - deploy or update.  Run as root (or a user in the docker group).
#
#   ./deploy.sh            deploy the version set in .env (APP_VERSION)
#   ./deploy.sh 1.0.7      deploy (or roll back to) a specific release, and save it in .env
#   ./deploy.sh latest     follow the newest image
#
# An existing database is backed up to backups/ first, because a new version can
# change it. If the backup fails, nothing is deployed. To deploy anyway:
#   SKIP_BACKUP=1 ./deploy.sh      (with sudo: sudo SKIP_BACKUP=1 ./deploy.sh)
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

if [[ ! -f .env ]]; then
  echo "Missing .env. Run: cp .env.example .env && nano .env" >&2
  exit 1
fi

if [[ $# -ge 1 ]]; then
  if [[ ! "$1" =~ ^([0-9]+(\.[0-9]+){0,2}|latest)$ ]]; then
    echo "Invalid version '$1' (expected e.g. 1.0.7 or latest)" >&2
    exit 1
  fi
  if grep -q '^APP_VERSION=' .env; then
    sed -i.bak "s/^APP_VERSION=.*/APP_VERSION=$1/" .env && rm -f .env.bak
  else
    echo "APP_VERSION=$1" >> .env
  fi
fi

if grep -q '^COMPOSE_FILE=docker-compose.local.yml' .env; then
  echo "This .env is the local (PC) setup from .env.local.example. On the VPS use: cp .env.example .env" >&2
  exit 1
fi

# Generate secrets that are missing or empty in .env (first deployment, or an
# upgrade from 1.x). They are written once and then kept.
ensure_secret() {
  local name="$1" value
  if ! grep -qE "^${name}=.+" .env; then
    value="$(openssl rand -hex 32 2>/dev/null || tr -dc 'a-f0-9' < /dev/urandom | head -c 64)"
    if grep -q "^${name}=" .env; then
      sed -i.bak "s/^${name}=.*/${name}=${value}/" .env && rm -f .env.bak
    else
      printf '\n%s=%s\n' "$name" "$value" >> .env
    fi
    echo "==> Generated $name in .env"
  fi
}
ensure_secret SECRET_KEY
ensure_secret POSTGRES_PASSWORD
chmod 600 .env

# Read only the values this script needs. .env is not run through bash, so
# passwords may contain $ < > & and other characters bash would interpret.
env_value() {
  local line
  line="$(grep -E "^$1=" .env | tail -n 1 || true)"
  line="${line#*=}"; line="${line%$'\r'}"
  if [[ "$line" == \"*\" || "$line" == \'*\' ]]; then line="${line:1:${#line}-2}"; fi
  printf '%s' "$line"
}
DOMAIN="$(env_value DOMAIN)"
ACME_EMAIL="$(env_value ACME_EMAIL)"
APP_IMAGE="$(env_value APP_IMAGE)"
APP_VERSION="$(env_value APP_VERSION)"
for var in DOMAIN ACME_EMAIL; do
  if [[ -z "${!var:-}" || "${!var}" == "you@example.com" ]]; then
    echo "Please set $var in .env" >&2
    exit 1
  fi
done

mkdir -p data/contacts data/meta pgdata
if [[ $EUID -eq 0 ]]; then chown -R 10001:10001 data; fi

echo "==> Deploying ${APP_IMAGE:-ghcr.io/xitoss/qr-contact}:${APP_VERSION:-latest} on https://$DOMAIN"
docker compose pull

if [[ "${SKIP_BACKUP:-}" == "1" ]]; then
  echo "==> Skipping the backup (SKIP_BACKUP=1)"
else
  db_running="$(docker compose ps -q --status running db)"
  if [[ -z "$db_running" && -f pgdata/PG_VERSION ]]; then     # stopped, for example after "docker compose down"
    docker compose up -d --wait db
    db_running=1
  fi
  if [[ -n "$db_running" ]]; then
    echo "==> Backing up before the update"
    if ! bash ./backup.sh --local; then
      echo "Backup failed, so nothing was deployed. Fix it, or deploy without one: SKIP_BACKUP=1 ./deploy.sh" >&2
      exit 1
    fi
  else
    echo "==> No running database yet, nothing to back up"
  fi
fi

docker compose up -d --remove-orphans

# A Caddyfile changed by git pull. The container sees the Caddyfile as one mounted
# file, and git pull replaces that file instead of editing it, so the running
# container keeps the old copy and `caddy reload` would load the old settings
# again. When the copies differ: check the new file in a throw-away container,
# then recreate Caddy (a second or two). An invalid file is refused and the old
# Caddy keeps running.
if ! docker compose exec -T caddy cat /etc/caddy/Caddyfile 2>/dev/null | cmp -s - Caddyfile; then
  echo "==> The Caddyfile changed: checking it"
  if docker compose run --rm --no-deps -T caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; then
    docker compose up -d --no-deps --force-recreate caddy
  else
    echo "    The new Caddyfile has an error and was NOT loaded; the old one is still in use." >&2
    echo "    See it: docker compose run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile" >&2
  fi
else
  # Same file (or edited in place on the server): a reload is enough and drops no connections.
  docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 || true
fi

echo "==> Waiting for the app to become healthy (it applies database migrations on start)"
container="$(docker compose ps -q app)"
for _ in $(seq 1 60); do
  status="$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null || echo starting)"
  [[ "$status" == "healthy" ]] && break
  sleep 2
done
if [[ "$status" != "healthy" ]]; then
  echo "App did not become healthy. Logs:" >&2
  docker compose logs --tail 50 app >&2
  exit 1
fi

running="$(docker compose exec -T app python -c "import os; print(os.environ.get('APP_VERSION', '?'))")"
echo "==> Running version $running"
if curl -fsS --max-time 10 "https://$DOMAIN/healthz" >/dev/null 2>&1; then
  echo "==> https://$DOMAIN is up"
else
  echo "    https://$DOMAIN is not reachable yet. Check DNS (A record -> this server) and ports 80/443;"
  echo "    the first certificate can take a minute. Logs: docker compose logs caddy"
fi

# First deployment: create the first admin interactively. The password is typed
# at a hidden prompt and only its hash is stored, in the database; it is never
# written to .env or any other file. Later deployments skip this step.
if docker compose exec -T app python -m softcard.manage has-admin; then
  :
elif [[ -t 0 && -t 1 ]]; then
  echo
  echo "==> No admin account yet. Create the first one for https://admin.$DOMAIN"
  until docker compose exec app python -m softcard.manage create-admin; do
    read -r -p "    Admin account not created. Try again? [Y/n] " answer
    [[ "$answer" =~ ^[Nn] ]] && break
  done
else
  echo "==> No admin account yet. Create one with (in $(pwd)):"
  echo "    sudo docker compose exec app python -m softcard.manage create-admin"
fi
echo "==> Admin panel: https://admin.$DOMAIN (needs a DNS A record for admin.$DOMAIN)"

docker image prune -f >/dev/null
