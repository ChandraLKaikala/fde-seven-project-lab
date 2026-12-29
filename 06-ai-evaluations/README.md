# 06 · AI evaluations — changelog workshop
Reference: [Braintrust AI Engineer workshop](https://youtu.be/9iN-cPnp7xg), [official talk resources](https://ai.engineer/talks/9iN-cPnp7xg-evals-workshop-mastering-ai-evaluation).
Run `node run.mjs` using Node 22 for deterministic offline reference experiments. Scorers evaluate exact source accuracy, completeness and formatting separately. Run `node run.mjs --regression` to demonstrate a deliberately failing comparison. Output JSON, traces and human feedback stay local (`node feedback.mjs 1 fail "Missing source"`). No scores claim model quality: this baseline is a deterministic task, not a real LLM. The optional SDK module requires `npm ci` and explicit Braintrust credentials; hosted execution was not tested. For actual local AI generation, start Ollama and run `node run.mjs --llm`; the same five cases and scorers evaluate strict source adherence, completeness and formatting. The previous full-stack CI ran the local model; current model-specific results are available in Actions. A human-validated semantic judge remains an extension.

## v4 experiments
The workbench accepts a public GitHub repository and uses up to 12 actual commit messages after its latest release (or recent commits if no release exists). Anonymous GitHub API limits apply; evidence and any truncation are displayed. Compare structured and compact prompts in LLM mode; reference and intentional regression stay deterministic. Reports retain mode, variant, source, output, independent scores, latency and human feedback. The strict scorer tests source fidelity, not general semantic quality.

### Optional Databricks Free Edition verification

Run `node run.mjs` here. With the trusted AWS workspace host, token and existing serverless SQL warehouse ID supplied through `DATABRICKS_HOST`, `DATABRICKS_TOKEN` and `DATABRICKS_WAREHOUSE_ID`, run `python serverless_check.py eval-report.json`. Only numeric scores leave the machine. One read-only SQL statement independently calculates counts, averages and cases below target for up to 100 cases. It consumes warehouse quota, creates no resources and exits nonzero for a regression or unavailable evidence. This verifies aggregation, not whether an LLM answer is factually correct. The Docker services still run separately.

For a saved browser or Docker experiment, open **AI evaluations**, select a run and click **Download numeric scores**. The file contains the case count, sequential IDs, per-case scores and averages. It omits source commits, generated output, feedback and credentials. Use `python serverless_check.py /path/to/eval-scores.json` with the same warehouse settings. Downloading the file runs no warehouse query.

The checker validates case order, score ranges and reported averages locally before submitting SQL. Duplicate JSON fields, inconsistent averages, malformed or truncated warehouse results and discrepancies fail verification. A valid report with any score below one returns a nonzero exit code and the count below target.

### Experiment input handling

The HTTP service accepts UTF-8 JSON objects up to 100,000 bytes. It returns 400 for malformed JSON, 413 for oversized requests and 422 for invalid fields. Choose `reference`, `llm` or `regression` and optionally `structured` or `compact`. Omit the repository for the built-in benchmark. Feedback requires a saved run and case, a pass/fail rating and a 3–2,000 character reason. Invalid requests leave history unchanged. Incomplete GitHub commit evidence fails the experiment. An explicitly empty comparison remains a valid no-changes case.

The SQL statement waits up to 50 seconds for a cold warehouse before cancellation. The HTTP timeout is 60 seconds. The checker rejects nonfinite JSON constants.

The checker requires a single inline aggregate and rejects contradictory chunk metadata or continuation links.

The verifier rejects successful-looking warehouse replies that include an error and JSON numbers that overflow to infinity.
