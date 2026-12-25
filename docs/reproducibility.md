# Reproducing the lab builds

The baseline for this batch is `1dede33fbe7fea1e17a6f7bc852d3a38a0f53556` on main, including invoice review PR #5. Run from the repository root with Node 22.18 or later and Docker Compose. The browser and local services have separate evidence paths. No Databricks resource is involved.

| ID | Baseline evidence | Verification on the proposed tree |
| --- | --- | --- |
| LAB-CI-002 | `.github/workflows/workbench.yml:16`, `pages-workbench.yml:21`, `demo-capture.yml:19` and `platform/runtime/portal.Dockerfile:4` resolved dependencies during builds. | Clean install from the workbench lock with install hooks disabled. Public Chromium tests and Docker gateway checks run separately in Workbench integration. Pages and demo-capture triggers stay unchanged. |
| LAB-CI-003 | `02-document-review/frontend/package.json:1`, `07-production-deployment/client/package.json:1` and `06-ai-evaluations/package.json:1` lacked adjacent locks. The requested optional Braintrust range had no matching release, leaving the SDK absent and a newly generated lock unusable with npm ci. | Each project has its own lock. Baseline CI imports the optional Eval function without submitting data or running a hosted evaluation. The standalone invoice build and production task client build use clean installs. |
| LAB-CI-004 | `compose.yaml:22,39,69`, `compose.pgvector.yaml:4`, and `07-production-deployment/compose.yaml:3` and `compose.dev.yaml:4` used mutable tags. | Four distinct service image indexes pinned by SHA-256. Confirm both default and pgvector gateway checks and review the image advisory output before adopting a pin. |
| LAB-REVIEW-005 | `platform/frontend/src/browser-api.js:103-113` checked a snapshot and wrote it in separate steps. | Use one editing tab. Web Locks reject overlapping writes in participating tabs. The browser tests hold the writer lock in one tab and attempt a second-tab approval, then verify stale approval rejection after a correction. SQLite still checks revisions within its write transaction. |

## Local acceptance

1. Run `python -m unittest discover -s tests -p test_supply_chain.py -v`. Check package roots, SHA-512 metadata, registry origins, immutable Compose references and Dockerfile copy order.
2. In each npm directory run `npm ci` for the invoice frontend and task client or `npm ci --ignore-scripts` for the workbench and optional SDK. Run `npm audit --package-lock-only` in all four. Lock validation does not replace advisory review. The workbench refresh to Transformers 4.3.2 addresses the previous sharp and tar advisory chains. Test optional on-device models separately before claiming model quality.
3. Run `npm run build` in each frontend. For public mode, in `platform/frontend` run `VITE_PUBLIC_MODE=1 npm run build`, install Playwright Chromium and run `npm run test:public`. In Docker mode follow [the service checks](../platform/README.md) with fictional data only.
4. Run `bash scripts/audit-compose.sh --list` to inspect intended image references. Run without arguments to report high and critical vulnerabilities from the public registry using a pinned Trivy scanner. It mounts only an ephemeral scanner cache. A scan error fails the job. A completed scan may still report vulnerabilities. Review affected packages, reachability and fixed versions before approval. The scan targets the runner architecture, not every architecture, Dockerfile base or locally built image.

## Updating and reverting

Review upstream release notes, compatibility and security advisories in a feature PR. Regenerate only the affected npm lock with `npm install --package-lock-only --ignore-scripts` after editing its manifest. Inspect the resulting package, origin and integrity changes, then repeat the clean builds. Use the same Node major as CI.

For a reviewed public tag, inspect the multi-platform digest and hash the returned bytes independently. Example for PostgreSQL:

```sh
ref=postgres:16-alpine
docker buildx imagetools inspect "$ref"
# Use the displayed top-level index digest, including sha256, as DIGEST.
docker buildx imagetools inspect "$ref@$DIGEST" --raw | sha256sum
```

Compare the computed value with the displayed index digest and check the required Linux architectures. Repeat for MongoDB 7, pgvector pg16, Ollama and the Trivy scanner. Change all matching references together. Revert the dependency or image change through a reviewed PR if compatibility regresses. Preserve volumes and avoid downgrading a database over incompatible persisted data.

## Remaining scope

Python dependencies still use per-module version ranges, for example `04-enterprise-rag/requirements.txt:1-10`. The Go service declares Go 1.23 and a specific MongoDB driver in `07-production-deployment/server/go.mod:3-5`, but no committed go.sum. Dockerfiles resolve transitive modules at build time. Existing tests exercise those runtimes. Python and Go dependency locking and dedicated vulnerability audits, Dockerfile base digests and independent model-download verification remain separate work.

## Database container remediation

The [upstream image scan](https://github.com/ChandraLKaikala/fde-seven-project-lab/actions/runs/51826601466/job/160225525328) reported CVE-2025-68121 in the Go standard library embedded in gosu on all three database images. Package detection alone does not establish exploitability. The [database Dockerfile](../platform/runtime/database/Dockerfile) preserves the original image digests and entrypoints, rebuilds [gosu 1.20](https://github.com/tianon/gosu/tree/29b939aa5bd4dc588af765b8248f6e39150d2565) using Go 1.27.5, checks the source archive and module checksums, and tests switching to the database user. Use a recent Docker BuildKit with ADD checksum support. Alpine BusyBox receives distribution updates. These repository updates vary over time. Use a fresh build to pick up fixes.

From the repository root, run the following with Docker Compose and Python 3.

```sh
docker compose -f compose.yaml -f compose.pgvector.yaml build --no-cache postgres mongo vector-db ollama
docker compose -f compose.yaml -f compose.pgvector.yaml up -d --wait postgres mongo vector-db ollama
bash scripts/audit-compose.sh --running
```

Workbench integration runs this audit after the service and pgvector checks. It exports the exact images by running container image ID, one at a time, without exporting database volumes. The scanner receives a read-only tarball and an ephemeral cache. Missing inventories, incorrect helper versions, scanner errors and critical runtime findings fail the check. All high and critical findings are printed, including unfixed OS issues. The separate upstream scan continues to show the original base images and Ollama.

### Ollama runtime

Rebuild the local Ollama service to apply the Ubuntu Noble login and passwd updates for CVE-2026-150246. The Dockerfile checks both package versions with dpkg. CI tests real model calls and checks the running image inventory for both packages and zero high or critical findings. Keep the existing model volume and never use the original upstream scan as evidence for the patched service.

### pgvector storage

The optional RAG backend builds [pgvector 1.0.0](https://github.com/pgvector/pgvector/tree/5ffa949c3f286ec8fe3b37ec4c17dd24d2522afc) against the pinned PostgreSQL 16 Alpine server. Verify the archive digest and extension version on upgrades. CI exercises retrieval, restarts the database and checks extension and vector persistence. The upstream report includes the retired Debian image for comparison.

Rebuild before starting the overlay. Compose creates a separate `vector-alpine-data` cache. The first query re-embeds the authorized source chunks. The old `vector-data` volume remains untouched. Never point Alpine at a Debian data directory. If the old volume contains extra data, back it up and validate a logical export and import in isolation before switching. For rollback restore the previous Compose and Dockerfile revision together and rebuild against the original volume. Do not use `down -v` on persistent installations.

[Debian CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) remains open for libxml2 on Trixie at review time. Monitor the vendor tracker and repeat the fresh build and scan when a stable fix arrives. Avoid mixing unstable packages into the pgvector image. To roll back, revert the Dockerfile and Compose changes together and recreate the affected services with the prior reviewed images. Retain the existing named volumes.

### MongoDB YAML parser and tools

The [running image report](https://github.com/ChandraLKaikala/fde-seven-project-lab/actions/runs/51839537993/job/160266852604) flagged three high findings in js-yaml 3.13.1 and seven in each of eight MongoDB utilities. The [official MongoDB Dockerfile](https://github.com/docker-library/mongo/blob/master/7.0/Dockerfile) installs its own standalone parser. Use the same two files from [js-yaml 3.15.3](https://registry.npmjs.org/js-yaml/3.15.3) on the maintained v3-legacy release line. Check the npm SHA-512 integrity and recompute the archive SHA-256 before changing the Dockerfile and expected scanner inventory. The running-image check parses a synthetic network configuration through mongosh, exercises all eight utility version commands and rejects missing, unexpected or vulnerable parser inventory.

The [100.20.1 release](https://github.com/mongodb/mongo-tools/tree/99fd6bc7140e31e0287a9b4ef7e03194d834c7f0) still shipped Go 1.27.3 and golang.org/x/net v0.61.0. The lab builds its eight commands as `100.20.1+lab.1` using Go 1.27.5 and x/net v0.65.0. The builder uses the same pinned Ubuntu MongoDB base as the runtime so that Kerberos and libc match. It preserves upstream Linux GSSAPI, failpoint and PIE options. The build checks all seven updated module licenses against the vendored release. It preserves the MongoDB Apache 2.0 license, third-party notices, Go license, change record and updated module checksums. See `/usr/share/doc/mongo-tools-lab`. This local overlay replaces the command files in the final image. The dpkg database continues to describe the original vendor package. Check each command's `--version` and the image inventory for the active build. Rebuild the image instead of upgrading packages in a running container.

When refreshing, compare the release commit, codeload archive SHA-256, Linux build flags, license and third-party notices. In a clean extraction of that commit, use the pinned Go toolchain and public checksum database to update x/net and its required golang.org/x modules. Review the go.mod diff and put only the added go.sum rows into `platform/runtime/database/mongo-tools.sum`. The build uses read-only module resolution in place of the old vendored code. Re-run `bash scripts/audit-compose.sh --running`. This tests all eight tools against synthetic data in a separate, network-isolated container and rejects missing or vulnerable tool inventories. The live database and named volumes are untouched. Retire this overlay when the official package passes the same tests and scan. No redistribution of a custom Debian package or image is part of the workflow.
