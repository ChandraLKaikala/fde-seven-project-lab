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
