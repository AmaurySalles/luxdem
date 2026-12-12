#!/usr/bin/env bash
# Laptop side of `publish` (#107): dump the published tables, build a bundle (Chroma copy +
# keyword index + manifest), rsync it to the beta server and activate it there.
# Run from the luxdem-app checkout, with luxdem_backend and luxdem_db up and no ingest running.
#   BETA_SERVER=deploy@<server-ip> deploy/beta/publish.sh
# BUNDLE_ONLY=1 builds the bundle without shipping it (dry runs).
set -euo pipefail

SERVER=${BETA_SERVER:-}
DB_USER=${DB_USER:-luxdem_admin}
DB_NAME=${DB_NAME:-luxdem_db}
REMOTE_ROOT=${REMOTE_ROOT:-/srv/luxdem}
here=$(cd "$(dirname "$0")" && pwd)
stamp=$(date -u +%Y%m%dT%H%M%SZ)
bundles=data/beta_bundles
mkdir -p "$bundles"

excludes=()
while read -r table; do
  [[ -z $table || $table == \#* ]] || excludes+=("--exclude-table=$table")
done < "$here/server_owned_tables.txt"

echo "== dump published tables"
docker exec luxdem_db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc --no-owner "${excludes[@]}" \
  > "$bundles/$stamp.db.dump"

echo "== build bundle $stamp"
docker exec luxdem_backend python3 -m app.typer_app build-beta-bundle-command \
  "/app/$bundles/$stamp.db.dump" "/app/$bundles/$stamp" 2>&1 | grep -E '^(BUNDLE|\{)' \
  | tee "$bundles/$stamp.log"
grep -q '^BUNDLE BUILT' "$bundles/$stamp.log"
rm "$bundles/$stamp.db.dump"

if [[ -n ${BUNDLE_ONLY:-} ]]; then
  echo "bundle at $bundles/$stamp (not shipped)"; exit 0
fi
: "${SERVER:?set BETA_SERVER=user@host}"

echo "== ship to $SERVER"
previous=$(ssh "$SERVER" "readlink -f $REMOTE_ROOT/current" || true)
# --link-dest: files unchanged since the previous release are hard-linked, not re-sent
rsync -a --partial ${previous:+--link-dest="$previous"} "$bundles/$stamp/" \
  "$SERVER:$REMOTE_ROOT/releases/$stamp/"

echo "== activate"
ssh "$SERVER" "$REMOTE_ROOT/app/deploy/beta/activate.sh $stamp"
