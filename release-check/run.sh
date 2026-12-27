#!/usr/bin/env bash
# Softcard release check (see run.cmd and README.md). Needs Docker.
#   bash release-check/run.sh                 everything
#   bash release-check/run.sh public,admin    only some parts
set -u
cd "$(dirname "$0")"
export REPORT_NAME="$(date +%Y-%m-%d_%H-%M)" ONLY="${1:-}"
docker compose down -v --remove-orphans >/dev/null 2>&1
docker compose up --build --abort-on-container-exit --exit-code-from check --attach check
code=$?
docker compose down -v --remove-orphans >/dev/null 2>&1
if [ -f "reports/$REPORT_NAME/index.html" ]; then
  echo; echo "Report: $(pwd)/reports/$REPORT_NAME/index.html"
else
  echo "No report was written. See the messages above."
fi
exit $code
