#!/usr/bin/env bash
# Beta DB backup (#107): the whole DB, server-owned tables (testers, feedback) included.
# Called by activate.sh before each restore, and nightly by cron (provision.sh).
#   backup.sh [label]
# BACKUP_REMOTE in .env (e.g. uXXXX@uXXXX.your-storagebox.de:luxdem) also copies it off-box.
set -euo pipefail

ROOT=${LUXDEM_ROOT:-/srv/luxdem}
here=$(cd "$(dirname "$0")" && pwd)
set -a; source "$ROOT/.env"; set +a
export COMPOSE_FILE=${COMPOSE_FILE:-$here/docker-compose.beta.yml}  # dry runs add files
compose=(docker compose --env-file "$ROOT/.env")
label=${1:-nightly}
file=$ROOT/backups/$(date -u +%Y%m%dT%H%M%SZ)-$label.dump
mkdir -p "$ROOT/backups"

"${compose[@]}" exec -T db \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "$file"
echo "backup: $file ($(du -h "$file" | cut -f1))"

# keep the 14 newest dumps on the box
ls -1 "$ROOT"/backups/*.dump | sort | head -n -14 | xargs -r rm --
if [[ -n ${BACKUP_REMOTE:-} ]]; then
  rsync -a -e 'ssh -p 23' "$file" "$BACKUP_REMOTE/"
fi
