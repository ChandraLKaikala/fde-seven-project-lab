#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v docker >/dev/null || { echo 'Install Docker Engine/Desktop with Docker Compose first: https://docs.docker.com/get-docker/' >&2; exit 1; }
docker compose version >/dev/null
docker compose up --build -d
if [[ "${1:-}" != "--no-models" ]]; then
  docker compose exec -T ollama ollama pull "${OLLAMA_MODEL:-qwen2.5:3b}"
  docker compose exec -T ollama ollama pull "${EMBED_MODEL:-nomic-embed-text}"
fi
echo 'Open http://localhost:8080 — all seven projects use the real Docker gateway.'
