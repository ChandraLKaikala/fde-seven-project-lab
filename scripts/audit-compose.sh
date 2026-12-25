#!/usr/bin/env bash
# Scan public references or exact local image exports. The scanner receives no source, credentials or Docker socket.
set -euo pipefail
cd "$(dirname "$0")/.."
scanner=aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
compose=(docker compose -f compose.yaml -f compose.pgvector.yaml)
images=$({ "${compose[@]}" config --images
           awk '$1 == "FROM" && $4 ~ /^db-/ { print $2 }' platform/runtime/database/Dockerfile
         } |
         grep -E '@sha256:[a-f0-9]{64}$' | sort -u)
[[ $(wc -l <<<"$images") -eq 4 ]] || { echo 'Expected four reviewed image digests' >&2; exit 1; }
if [[ "${1:-}" == --list ]]; then
  echo "$images"
  exit 0
fi
cache=$(mktemp -d)
trap 'rm -rf -- "$cache"' EXIT
if [[ "${1:-}" == --running ]]; then
  mkdir "$cache/scanner"
  failed=0
  for service in postgres mongo vector-db; do
    cid=$("${compose[@]}" ps -q "$service")
    image=$(docker inspect --format '{{.Image}}' "$cid")
    echo "Auditing $service $image"
    docker exec "$cid" gosu --version | grep -F '1.20 (go1.27.5 '
    docker image save "$image" > "$cache/image.tar"
    docker run --rm --cap-drop=ALL --security-opt=no-new-privileges \
      --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$cache/scanner:/cache" \
      -v "$cache/image.tar:/image.tar:ro" "$scanner" image --input /image.tar \
      --cache-dir /cache --timeout 10m --no-progress --scanners vuln \
      --severity HIGH,CRITICAL --format json --list-all-pkgs > "$cache/report.json"
    python3 scripts/check_image_report.py "$service" < "$cache/report.json" || failed=1
    rm "$cache/image.tar"
  done
  exit "$failed"
fi
while read -r image; do
  echo "Auditing $image"
  docker run --rm --cap-drop=ALL --security-opt=no-new-privileges \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$cache:/cache" "$scanner" \
    image --image-src remote --cache-dir /cache --timeout 10m --no-progress \
    --scanners vuln --severity HIGH,CRITICAL "$image"
done <<<"$images"
