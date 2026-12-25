# Real seven-project workbench
All seven modules are interactive, not screenshots. Two execution modes:

**Complete tutorial-aligned services (recommended).** Install Docker and Compose. From repo root:
```sh
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull nomic-embed-text
```
Open http://localhost:8080. The browser sends real HTTP requests through nginx: discovery to SQLite, document review to FastAPI/SQLite/Tesseract, enterprise integration to FastAPI/PostgreSQL, knowledge assistant to LangChain/Chroma/Ollama, TripMate to LangGraph checkpointed in SQLite, evaluations to Node/Ollama, and production task service to Go/MongoDB. No paid keys. To use a smaller model set OLLAMA_MODEL=qwen2.5:1.5b when launching Compose and pull that model. Data volumes persist across restarts; `docker compose down` stops the stack. Do not use `down -v` unless you want to erase local data.

**Free public browser execution.** The same React workbench deploys on GitHub Pages. It performs real browser-local operations with localStorage, PDF.js, Tesseract.js OCR, optional Transformers.js on-device models. The knowledge module defaults to instant keyword evidence; optional semantic mode downloads MiniLM embeddings and caches policy vectors. The Docker service caches per-role Chroma indexes and shows exact evidence if models are missing or citations fail verification. Citation checks are not proof of semantic correctness. evaluation LLM mode downloads SmolLM2. No server-side framework runs on Pages. The browser is not an enterprise auth boundary; all documentation and demo keys are public. Use fictional data only. The browser-local trip planner uses a deterministic local catalog with saved checkpoints; Docker mode executes LangGraph with local Ollama. Model weights may consume storage and need initial download; weak devices may be slow.

**Test:** `python platform/runtime/smoke.py` runs against Docker. `RUN_REAL_MODEL=1 python platform/runtime/smoke.py` additionally runs actual RAG, LangGraph and LLM evaluations after pulling models. GitHub Actions runs both, plus real browser UI tests. Never claim the small local model meets enterprise quality: see measured scores.

**Security:** This is an educational single-user local deployment. Loopback binding, fictional data, and scoped keys prevent accidental exposure; public browser mode stores data on the device. Change local demo secrets/keys and add TLS/auth/authorization, validation, backups, and rate limiting before any production use.

## v4 tutorial extensions
Default Compose still uses Chroma. To run PostgreSQL vector retrieval instead, use:
```sh
docker compose -f compose.yaml -f compose.pgvector.yaml up --build -d
docker compose restart portal
```
When switching back, run the default Compose command again. The additional local database volume persists. Knowledge uploads require the finance demo key; public documents cannot link to restricted source IDs. Graph retrieval expands explicit links and corrective mode uses a bounded synonym retry. The optional ColPali CLI is separate to avoid a large model download.

Agent chat and writing use Ollama; the binary calculator works independently. Article output requires human review. Evaluations accept a public GitHub URL or owner/repo, using an anonymous bounded API request. Docker media uploads are limited to 10 MB and remain in a named volume; Pages media stays in IndexedDB. Do not expose these unauthenticated demo services to the internet.

## Checking live activity

Keep Overview visible in one window. In another window on the same origin, add a fictional task in Production deployment. Open tasks should rise by one. Mark the task complete and check that the count returns to its original value. Any in-progress delivery case in the first window should stay open.

- **Browser mode** updates the overview on storage changes in other tabs of the same browser profile. A stale write detected after a long operation fails with a retry message. Save any unsent notes before reloading, inspect the latest records and retry. Browser storage provides no transaction isolation across tabs.
- **Docker mode** reads counters every 10 seconds and checks reachability for all seven modules every 30 seconds. Each interval starts after the previous check finishes. Reads time out after six seconds. Hidden tabs pause and resynchronize when visible. Use **Refresh status** for an immediate check.
- **Both modes** refresh counts at each delivery checkpoint. Live updates apply to Overview metrics and service status. Reopen an individual project to load other users' changes before editing its records.

A dash indicates missing or unavailable data. Zero means an empty result. The last check time records a refresh attempt, including partial failures. Reachability reflects each service's health endpoint and does not verify optional model availability.

| Metric | Docker gateway GET path | Count |
| --- | --- | --- |
| Requirements | `/api/discovery/activity` | All saved requirements |
| Review queue | `/api/review/activity` | Pending reviews and correction requests |
| Evaluation runs | `/api/eval/activity` | Persisted runs across restarts |
| Open tasks | `/api/deployment/api/activity` | All incomplete tasks |

Each successful response contains only a count, for example `{"count":0}`. To diagnose a missing counter, check `docker compose ps` and request the affected path under `http://localhost:8080`. If the path returns 404 after upgrading, rebuild the portal and corresponding service together. For a timeout or 5xx, inspect that service's local logs and storage. Keep logs private. The dashboard does not download invoices, task titles or model outputs to compute these counts.

From `platform/frontend`, run `node live.test.js` for the scheduler and partial failure tests. With dependencies and Playwright Chromium installed, run `VITE_PUBLIC_MODE=1 npm run build && npm run test:public` to include the browser tests. The suite starts its own local preview on port 4173.

## Local service keys

Omitting `EMPLOYEE_KEY`, `FINANCE_KEY` and `AGENT_KEY` keeps the published local demo defaults. All three are public examples. For custom access use independent, randomly generated keys and configure the matching client fields. Never commit keys. Each value must be 1–256 printable ASCII characters without spaces. Explicitly empty values stay empty in Compose.

The knowledge service rejects equal employee and finance credentials. If either role key is invalid, both roles and the knowledge health check return HTTP 503. The agent service independently checks its own key and returns 503 for invalid configuration. A missing or incorrect client credential on a configured service returns 401. Recreate the affected containers after correcting their environment. Do not expose the public browser-local demo or local APIs as an authenticated production service.

Agent requests reject blank prompts and notes. Thread IDs accept up to 80 letters, digits, underscores or hyphens. Approval decisions require JSON booleans. Knowledge document links are limited to eight authorized IDs of up to 64 characters each. Uploads accept up to 600 characters of comma-separated link metadata.

## One browser writer per profile

Use a single editing tab for the whole browser workspace. Other tabs may monitor activity. Where Web Locks are available, participating workbench tabs hold an exclusive origin lock from the start of a write request until it finishes. A competing request fails immediately. Wait for the active tab to finish, reload the record and verify the current fields before retrying. Browsers without Web Locks, older clients and direct storage edits cannot enforce this rule. Do not rely on browser storage for multiuser transactions. For transactional invoice revisions use the local SQLite service.

See [build reproducibility and advisory checks](../docs/reproducibility.md) for the lockfiles, image update process, verification commands and rollback considerations.
