#!/usr/bin/env bash
# Install the pinned arctic-embed2 build (digest 30685f…, runner llamacpp) in the beta Ollama
# (#107). A plain pull on Linux gets the ggml build (5de93a…), whose vectors drift from the
# collection's (cosine 0.982, #47). Run on the server, after uploading the Mac's blobs:
#   rsync ~/.ollama/models/blobs/sha256-{30685f516da4acfcce0b8afee7444afc9b60bc9628f269add5f7730c5e4be3b0,580877e54dd199a3f4577363a36f79bdae9bd09cc5e94b262a7dec5e5905a0bf,b56cb07cbd6e1b8616264696a02e9d9b5d867f470a31b5b7d58e619b3f271b78} \
#     deploy@<server>:/srv/luxdem/arctic_blobs/
#   ssh deploy@<server> /srv/luxdem/app/deploy/beta/install_arctic.sh
set -euo pipefail

ROOT=${LUXDEM_ROOT:-/srv/luxdem}
here=$(cd "$(dirname "$0")" && pwd)
uploaded=${1:-$ROOT/arctic_blobs}
pinned=30685f516da4acfcce0b8afee7444afc9b60bc9628f269add5f7730c5e4be3b0
models=$ROOT/ollama_data/models
set -a; source "$ROOT/.env"; set +a
export COMPOSE_FILE=${COMPOSE_FILE:-$here/docker-compose.beta.yml}  # dry runs add files
compose=(docker compose --env-file "$ROOT/.env")

for blob in $pinned 580877e54dd199a3f4577363a36f79bdae9bd09cc5e94b262a7dec5e5905a0bf \
            b56cb07cbd6e1b8616264696a02e9d9b5d867f470a31b5b7d58e619b3f271b78; do
  echo "$blob  $uploaded/sha256-$blob" | sha256sum -c --quiet
done

wait_for_ollama() {
  for _ in $(seq 30); do
    "${compose[@]}" exec -T ollama ollama list >/dev/null 2>&1 && return; sleep 1
  done
  echo "ollama did not start"; exit 1
}

echo "== pull (manifest list, template blob, ggml build)"
"${compose[@]}" up -d ollama
wait_for_ollama
"${compose[@]}" exec -T ollama ollama pull snowflake-arctic-embed2 >/dev/null

echo "== point the tag at the llamacpp build"
"${compose[@]}" stop ollama
cp -n "$uploaded"/sha256-* "$models/blobs/"
ln -sfn "../../../../blobs/sha256-$pinned" \
  "$models/manifests-v2/ollama.com/library/snowflake-arctic-embed2/latest"
"${compose[@]}" up -d ollama
wait_for_ollama

listed=$("${compose[@]}" exec -T ollama ollama list | grep snowflake-arctic-embed2)
echo "$listed"
[[ $listed == *${pinned:0:12}* ]] && echo "ARCTIC PINNED" || { echo "WRONG DIGEST"; exit 1; }
