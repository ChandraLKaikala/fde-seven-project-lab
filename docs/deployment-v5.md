# Deployment and verification

## Public, no additional account

Open [FDE Engineering Lab](https://chandralkaikala.github.io/fde-seven-project-lab/). GitHub Pages serves the original React app. It runs browser-local data operations, PDF/OCR support and optional on-device models; the full Python/Go databases and LangGraph server are **not** hosted by Pages. Open-Meteo forecasts and public GitHub evidence are optional, external public requests; do not enter sensitive information.

## Full stack, no paid API

Install Docker and Docker Compose, then from the clone:

```sh
bash scripts/start-lab.sh
```

Use `bash scripts/start-lab.sh --no-models` for deterministic data operations and the connected delivery case without downloading LLM weights. The full gateway is loopback-only at http://localhost:8080. Use `docker compose down` to stop, preserving named volumes. Data and model downloads are in Docker volumes. `docker compose down -v` removes them permanently.

## Guided delivery case

On the overview choose **Start delivery case**. The eight checkpoints exercise all seven projects with a synthetic invoice and explicit human approval: discovery, extraction, approval, integration, RAG, agent reconciliation, evaluations, and release task. Each stage uses the actual API of the selected runtime; inspect and export the real response evidence. Progress is stored per browser tab/session and survives reload. Existing backend records are retained if a new case is started. The quality gate tests the changelog evaluator's own benchmark, not the financial invoice or general LLM accuracy.

## Automated checks

The GitHub Actions workbench integration workflow checks the browser-only app, starts the full Docker stack, runs real HTTP smoke tests, runs the guided case in Chromium against the actual Docker gateway and tests the local LLM and optional pgvector store. The Pages workflow independently builds and tests the browser version before publishing. Live weather has a deterministic provider-response browser contract test; real availability depends on Open-Meteo.

## Free online server boundary

A public always-on server cannot be provisioned from GitHub Pages. A separately authorized VM with adequate resources and a secure public ingress is needed. No new cloud account was created. If provisioned later, install the same Docker stack on that VM, set strong secrets, place a TLS-authenticated reverse proxy in front of loopback port 8080, and restrict use to authorized demo users. Do not expose raw PostgreSQL, MongoDB, Ollama or the existing shared demo services publicly. User/account isolation, backups and broader load/security testing are required before production use.
