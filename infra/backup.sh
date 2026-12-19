#!/usr/bin/env bash
# Softcard - back up the database (accounts + profiles) and data/ (1.x cards)
# to backups/, keeping 30 days. Installed as a daily cron job by install.sh, and
# run by deploy.sh before every update.
#
#   ./backup.sh           back up, then copy backups/ to BACKUP_REMOTE (if set in .env)
#   ./backup.sh --local   back up on this server only
#
# BACKUP_REMOTE is an rclone destination (see README.md, "Backups"). Files are
# only ever added there, never deleted.
#
# Restore the database: see README.md, "Restoring the database".
# Restore 1.x cards:
#   tar -xzf backups/qrcontact-data-YYYYmmdd-HHMMSS.tar.gz
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

case "${1:-}" in
  ""|--local) ;;
  *) echo "Usage: ./backup.sh [--local]" >&2; exit 1 ;;
esac

mkdir -p backups
stamp="$(date +%Y%m%d-%H%M%S)"

db_file="backups/qrcontact-db-$stamp.dump"
docker compose exec -T db pg_dump -U qrcontact -d qrcontact --format=custom > "$db_file.tmp"
chmod 600 "$db_file.tmp"
# A dump that cannot be read back is not a backup.
docker compose exec -T db pg_restore --list < "$db_file.tmp" > /dev/null
mv "$db_file.tmp" "$db_file"

data_file="backups/qrcontact-data-$stamp.tar.gz"
tar -czf "$data_file" data
chmod 600 "$data_file"

find backups -name 'qrcontact-db-*.dump' -mtime +30 -delete
find backups -name 'qrcontact-data-*.tar.gz' -mtime +30 -delete
echo "$(date -Is) backup written: $db_file ($(du -h "$db_file" | cut -f1)), $data_file ($(du -h "$data_file" | cut -f1))"

# Copy to another place, so losing this server does not lose the backups too.
remote=""
if [[ -f .env ]]; then
  remote="$(grep -E '^BACKUP_REMOTE=' .env | tail -n 1 || true)"
  remote="${remote#*=}"; remote="${remote%$'\r'}"
  if [[ "$remote" == \"*\" || "$remote" == \'*\' ]]; then remote="${remote:1:${#remote}-2}"; fi
fi
if [[ "${1:-}" == "--local" ]]; then
  :
elif [[ -z "$remote" ]]; then
  echo "    NOTE: this backup is only on this server. Set BACKUP_REMOTE in .env to copy it elsewhere."
elif ! command -v rclone > /dev/null; then
  echo "    ERROR: BACKUP_REMOTE is set but rclone is not installed (apt install rclone)" >&2
  exit 1
elif rclone copy backups "$remote" --include 'qrcontact-*.dump' --include 'qrcontact-*.tar.gz'; then
  echo "$(date -Is) backups copied to $remote"
else
  echo "    ERROR: could not copy the backups to $remote (they are still in backups/)" >&2
  exit 1
fi
