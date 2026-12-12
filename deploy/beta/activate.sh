#!/usr/bin/env bash
# Server side of `publish` (#107): verify a received bundle, back up the DB, restore the
# published tables, switch `current` to the bundle and smoke-test search.
#   activate.sh <release>               # a new release in releases/
#   activate.sh <release> --rollback    # back to an earlier, already verified release
set -euo pipefail

release=${1:?release name}
mode=${2:-}
ROOT=${LUXDEM_ROOT:-/srv/luxdem}
here=$(cd "$(dirname "$0")" && pwd)
bundle=$ROOT/releases/$release
set -a; source "$ROOT/.env"; set +a
export COMPOSE_FILE=${COMPOSE_FILE:-$here/docker-compose.beta.yml}  # dry runs add files
compose=(docker compose --env-file "$ROOT/.env")
[[ -d $bundle ]] || { echo "no release $bundle"; exit 1; }

if [[ $mode != --rollback ]]; then
  echo "== verify $release"
  out=$("${compose[@]}" run --rm --no-deps -v "$bundle:/bundle:ro" site \
        python3 -m app.typer_app verify-beta-bundle-command /bundle 2>&1 | grep '^BUNDLE' || true)
  echo "$out"
  [[ $out == "BUNDLE OK"* ]] || { echo "not activated"; exit 1; }
fi

echo "== back up the DB before restoring"
"$here/backup.sh" "pre-$release"

echo "== restore published tables"
"${compose[@]}" exec -T db pg_restore --clean --if-exists --no-owner --single-transaction \
  -U "$POSTGRES_USER" -d "$POSTGRES_DB" < "$bundle/db.dump"

echo "== switch current -> $release"
ln -sfn "$bundle" "$ROOT/current.new"
mv -T "$ROOT/current.new" "$ROOT/current"
"${compose[@]}" up -d --force-recreate site

echo "== smoke test: hybrid search through the server's Ollama"
"${compose[@]}" exec -T site python3 -m app.typer_app score-questions-command \
  --host http://ollama:11434 --keyword-index /app/data/keyword_index.sqlite \
  --out /tmp/question_eval_report.json 2>/dev/null | grep -E '"(hit|rank|found)' || true

echo "== keep the last 3 releases"
ls -1d "$ROOT"/releases/*/ | sort | head -n -3 | while read -r old; do
  [[ $(readlink -f "$ROOT/current") == "${old%/}" ]] || rm -rf "$old"
done
echo "ACTIVATED $release"
