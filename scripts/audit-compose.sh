#!/usr/bin/env bash
# Scan public references or exact local image exports. The scanner receives no source, credentials or Docker socket.
set -euo pipefail
cd "$(dirname "$0")/.."
scanner=aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
compose=(docker compose -f compose.yaml -f compose.pgvector.yaml)
# Keep the retired Debian base in the comparison report during migration.
images=$({ echo 'pgvector/pgvector:pg16@sha256:e6d8e5e37ceb25639628e11ca011b90ff6f2b7beb9c2698b2575f3b0038a4c30'
           awk '$1 == "FROM" {print $2}' platform/runtime/ollama/Dockerfile
           "${compose[@]}" config --images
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
  for service in postgres mongo vector-db ollama; do
    cid=$("${compose[@]}" ps -q "$service")
    image=$(docker inspect --format '{{.Image}}' "$cid")
    echo "Auditing $service $image"
    if [[ "$service" == ollama ]]; then
      docker exec "$cid" ollama --version
      docker exec "$cid" dpkg-query -W login passwd
    else
      docker exec "$cid" gosu --version | grep -F '1.20 (go1.27.5 '
    fi
    if [[ "$service" == mongo ]]; then
      # Exercise the same bundle and load() path as the Mongo entrypoint.
      docker exec --user mongodb -e HOME=/tmp "$cid" mongosh --norc --nodb --quiet --eval '
        load("/js-yaml.js");
        const config = jsyaml.load("net:\n  port: 27017\n  bindIp: 127.0.0.1\n");
        if (config.net.port !== 27017 || config.net.bindIp !== "127.0.0.1") {
          throw new Error("Unexpected MongoDB YAML parse result");
        }
        print(JSON.stringify(config));
      '
      docker exec "$cid" sh -ec '
        dpkg-query -W mongodb-database-tools
        for tool in bsondump mongodump mongoexport mongofiles mongoimport mongorestore mongostat mongotop; do
          version=$("$tool" --version)
          echo "$version"
          echo "$version" | grep -F "100.20.1+lab.1"
        done
      '
      docker run --rm --init --network none --user mongodb -e HOME=/tmp --entrypoint bash \
        -i "$image" -s < scripts/test-mongo-tools.sh
    fi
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
