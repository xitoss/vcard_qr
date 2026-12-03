#!/usr/bin/env bash
# QR Contact - back up the database (accounts + profiles) and data/ (1.x cards)
# to backups/, keeping 30 days. Installed as a daily cron job by install.sh.
#
# Restore the database (from the infra directory):
#   docker compose exec -T db pg_restore -U qrcontact -d qrcontact --clean --if-exists < backups/qrcontact-db-YYYYmmdd-HHMMSS.dump
# Restore 1.x cards:
#   tar -xzf backups/qrcontact-data-YYYYmmdd-HHMMSS.tar.gz
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
mkdir -p backups
stamp="$(date +%Y%m%d-%H%M%S)"

db_file="backups/qrcontact-db-$stamp.dump"
docker compose exec -T db pg_dump -U qrcontact -d qrcontact --format=custom > "$db_file.tmp"
mv "$db_file.tmp" "$db_file"
chmod 600 "$db_file"

data_file="backups/qrcontact-data-$stamp.tar.gz"
tar -czf "$data_file" data
chmod 600 "$data_file"

find backups -name 'qrcontact-db-*.dump' -mtime +30 -delete
find backups -name 'qrcontact-data-*.tar.gz' -mtime +30 -delete
echo "$(date -Is) backup written: $db_file ($(du -h "$db_file" | cut -f1)), $data_file ($(du -h "$data_file" | cut -f1))"
