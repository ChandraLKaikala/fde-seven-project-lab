#!/usr/bin/env bash
# Public registry reads only. The scanner receives no source, credentials or Docker socket.
set -euo pipefail
cd "$(dirname "$0")/.."
scanner=aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
images=$(docker compose -f compose.yaml -f compose.pgvector.yaml config --images |
         grep -E '@sha256:[a-f0-9]{64}$' | sort -u)
[[ $(wc -l <<<"$images") -eq 4 ]] || { echo 'Expected four reviewed image digests' >&2; exit 1; }
if [[ "${1:-}" == --list ]]; then
  echo "$images"
  exit 0
fi
cache=$(mktemp -d)
trap 'rm -rf -- "$cache"' EXIT
while read -r image; do
  echo "Auditing $image"
  docker run --rm --cap-drop=ALL --security-opt=no-new-privileges \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$cache:/cache" "$scanner" \
    image --image-src remote --cache-dir /cache --timeout 10m --no-progress \
    --scanners vuln --severity HIGH,CRITICAL "$image"
done <<<"$images"
