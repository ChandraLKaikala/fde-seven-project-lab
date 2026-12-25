# FDE Seven Project Lab

## Workbench v5.0 — connected delivery workspace

- A new guided end-to-end delivery case writes and reads real project records across all seven modules, with human invoice approval, cited financial evidence, tool-routed reconciliation, quality regression detection, persisted release task and exportable evidence. The reference quality gate is an evaluator benchmark, not independent validation of the invoice.
- Redesigned enterprise UI, source-document previews, server-side paginated social API search, repeatable retrieval hit-rate benchmark, paired evaluation-run comparisons, optional live travel weather via Open-Meteo and an original one-click Go/IndexedDB media clip.
- Public GitHub Pages remains free; [run the full Docker backend](docs/deployment-v5.md) with one command and no paid model API. GitHub Actions verifies the actual service gateway in Chromium as well as individual service smoke tests.
- Course fidelity remains independently implemented functionality, not a copy of instructors' proprietary interfaces; paid provider integrations and live hosting still require authorization.

## Workbench v4.0 — tutorial alignment expansion

- Customer discovery risk register, mitigations and export; multilingual labeled invoice parsing and scanned PDF OCR.
- SQLAlchemy/Alembic schema migrations, indexed vote aggregation and bounded post search.
- Knowledge ingestion (TXT, MD, PDF and image OCR), role-scoped graph traversal and LangGraph corrective retrieval; optional local [pgvector with a separate Alpine cache volume](docs/reproducibility.md#pgvector-storage) and ColPali visual retrieval lab.
- Three agent applications: travel plan with approval, persistent conversational assistant with calculator, and four-stage writing workflow.
- Actual public GitHub changelog evidence, prompt variants, experiment history and feedback.
- Local video catalog with IndexedDB browser storage or Go Range streaming and MongoDB metadata, Docker development stack and opt-in GHCR workflow.

See [the detailed course map](docs/tutorial-alignment.md) for exact coverage and remaining differences. The full backend is local; the public browser port deliberately does not claim to run Python, Go, PostgreSQL or MongoDB.

## Prior v3 enhancements

- Redesigned project overview with real local activity counts, service health, responsive navigation, dark mode, and keyboard project search (Ctrl/Cmd+K). Theme changes are stored locally and encoded in the URL; environments that clear local storage or rewrite navigation URLs may require selecting the theme again.
- Instant policy evidence without downloading a model; opt-in semantic retrieval with per-role vector-index caching and explicit cited excerpt fallback.
- More robust evaluation metrics distinguish factual precision, coverage and formatting; structured Ollama output is scored without substituting reference answers.
- Searchable invoice queue and task board, score bars, better status feedback and browser tests covering desktop/mobile navigation and persisted themes. Public deployment is gated on browser tests.

## Run the actual seven-project workbench

**[Open the public browser workbench](https://chandralkaikala.github.io/fde-seven-project-lab/)** or run all seven actual services using [the full-stack Docker workbench](platform/README.md). Browser mode performs real local operations and optional on-device ML, whereas Docker mode uses the full tutorial stack.

```sh
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull nomic-embed-text
```
Open http://localhost:8080 for the React workbench. Use fictional data only.


A tutorial-aligned, independently written portfolio of seven Forward Deployed Engineering projects. All sample customers, invoices and business data are fictional. This is a learning implementation, not a production-certified system or the instructors' original code.

| # | Project | Reference and implementation |
|---|---|---|
| 1 | [Customer Discovery](01-customer-discovery/) | [Business Analyst Training](https://www.youtube.com/watch?v=8y_nrf2g76c) — scope, interviews, process, backlog and acceptance criteria |
| 2 | [Document Review](02-document-review/) | [Dave Ebbelaar](https://www.youtube.com/watch?v=YYeZh6Hac9E) — FastAPI, React, SQLite, invoice/receipt extraction and finance decision workflow |
| 3 | [Enterprise Integration](03-enterprise-integration/) | [Sanjeev Thiyagarajan / freeCodeCamp](https://www.youtube.com/watch?v=0sOvCWFmrtA) — FastAPI CRUD, SQLAlchemy, PostgreSQL, OAuth2/JWT, votes and tests |
| 4 | [Enterprise RAG](04-enterprise-rag/) | [Paulo Dichone / freeCodeCamp](https://www.youtube.com/watch?v=mHxLXzYjQRE) — LangChain, Chroma, hybrid retrieval, role filtering and tracing |
| 5 | [Agentic Workflows](05-agentic-workflows/) | [Boktiar Ahmed Bappy / freeCodeCamp](https://www.youtube.com/watch?v=Zy7EXDONlTY) — LangGraph stateful assistant, tool routing, checkpointing, approval, and TripMate planner |
| 6 | [AI Evaluations](06-ai-evaluations/) | [Braintrust workshop](https://www.youtube.com/watch?v=9iN-cPnp7xg) — changelog generation, dataset, scorers, experiments and human feedback |
| 7 | [Production Deployment](07-production-deployment/) | [freeCodeCamp Docker & CI/CD](https://www.youtube.com/watch?v=lEcULR30-GM) — React, Go, MongoDB, Docker Compose and GitHub Actions |

## Getting started (no API bill)

1. Clone this repository; use Python 3.12, Node.js 22, Go 1.23 and Docker/Compose as each project requires.
2. Each module has its own README and dependencies. Start with `01-customer-discovery`, then work down the table. Use `python -m venv .venv` for Python modules and activate it before installing requirements.
3. Local Ollama is optional for the baseline and required for generative workflows. Install it from https://ollama.com and run `ollama pull qwen2.5:3b` plus `ollama pull nomic-embed-text` for RAG. Performance depends on hardware.
4. Do not set a paid provider key by default. The tutorial's Azure, cloud deployment and SaaS telemetry are optional integrations, not provisioned services. See [source and cost matrix](docs/tutorial-alignment.md).
5. Run baseline tests from repository root: `python -m unittest discover -s tests -v` (requires the document-review requirements). The optional framework projects have additional setup and CI checks.

**Deployment:** GitHub Pages hosts an interactive browser-local version. It does not host Python/Go servers or databases; the complete Compose stack does. No paid cloud resources are assumed.

Never use real supplier documents, employee identifiers, payment details, or credentials with this demo. For real deployment add external authentication, TLS, rate limiting, backups, retention, load tests and security review.

### Live activity and verification

The [seven-stage LinkedIn roadmap](https://www.linkedin.com/posts/arabinda-pani-56783320_if-i-had-to-become-a-forward-deployed-engineer-share-7538584969921658880-nG-o/) maps to the [implementation and limitations](docs/tutorial-alignment.md). In Compose the dashboard polls aggregate counters for requirements, unresolved invoice reviews, completed evaluation runs and open tasks. Counts are independent observations across services, not a transaction. The evaluation service uses a single writer per data directory and rebuilds its counter from the run journal at startup. Browser-only mode uses local data and cross-tab updates. Use fictional data only. The local demo credentials and local storage are unsuitable for a public production tenant.

[Optional Databricks Free Edition verification](06-ai-evaluations/README.md#optional-databricks-free-edition-verification) checks evaluation metrics through a parameterized serverless query. The Docker stack and databases remain separate. Review amounts require plain nonnegative decimals with at most 16 integer digits and two decimal places. Nonfinite KPI values and whitespace-only approval reasons are rejected.
