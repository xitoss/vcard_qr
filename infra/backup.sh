#!/usr/bin/env bash
# QR Contact - back up data/ (contacts + meta) to backups/, keeping 30 days.
# Installed as a daily cron job by install.sh. Restore:
#   tar -xzf backups/qrcontact-data-YYYYmmdd-HHMMSS.tar.gz   (from the infra directory)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
mkdir -p backups
file="backups/qrcontact-data-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$file" data
chmod 600 "$file"
find backups -name 'qrcontact-data-*.tar.gz' -mtime +30 -delete
echo "$(date -Is) backup written: $file ($(du -h "$file" | cut -f1))"
