# AI QA Copilot · 29 December 2026

**Four-service Docker stack verified locally.** Phase 4 previously used five approved EURI calls. Phase 4.1 made none. Three approved Phase 3 EURI chat requests completed. Phase 2 used two approved EURI batches. Phase 2.1 reused all 30 stored cases and used one approved batch of 40 synthetic query texts. Interactive usage remains opt-in. See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the roadmap and [README.md](README.md) for first-time installation.

## Phase 5.4 AWS lab verified and stopped

Resumed the existing Stockholm stack `qa-copilot-54` on 29 December 2026. EC2 `i-0ed39f09ca35a843b` was stopped on arrival. Restarted it without rebuilding. The frontend, backend, PostgreSQL and Redis were healthy. The synthetic copy contained 30 cases, 30 embeddings, 40 evaluation vectors and zero approved cases. The dashboard, requirements, keyword search and Redis-backed WebSocket start/stop passed through the Session Manager tunnel on port 13001 with live AI disabled.

Verified the two-hour stop timer was enabled and active. Requested an early stop at 20:59:36 UTC and confirmed the instance reached stopped. The encrypted 16 GiB volume `vol-0f03391b5ec54d13c` remains attached. Removed the temporary S3 object and bucket. No EURI calls, new infrastructure or builds on resume. See [restart and cleanup](README.md#phase-54-private-aws-lab).

## Phase 5.2 GitHub Actions CI

Added [CI](.github/workflows/ci.yml) for pushes and pull requests to main. Local verification passed actionlint, both cached Docker builds, REST and WebSocket smoke checks, 63 Pytest tests and 12 Playwright tests. The hosted runner has not run yet. No EURI calls, image publishing or deployment.

## Phase 5.1 Docker Desktop restart from Git Bash

Resume check passed. All four existing services were healthy with infra_qa_data attached. The REST and WebSocket smoke checks passed without a rebuild, restart or external API call.

```bash
cd /c/Users/Dersim/ClaudeProjects/ai-qa-copilot
docker compose --env-file .env -f infra/compose.yaml up --no-build -d --wait
docker compose --env-file .env -f infra/compose.yaml ps
docker compose --env-file .env -f infra/compose.yaml exec -T backend python - < infra/smoke.py
```

[Docker dashboard](http://127.0.0.1:3001) and [readiness](http://127.0.0.1:8001/health/ready) use separate loopback ports because development uses 3000 and 8000. See [the runbook](README.md#run-all-four-services-with-docker-desktop) for shutdown, logs, rebuilds and troubleshooting.

- Both multi-stage builds passed. All four services were healthy. The Next.js process ran as node (1000) and FastAPI as qa (10001). The local key was absent from image metadata, build history and packaged application files. No EURI calls, AWS resources or deployment workflows were involved.
- The original infra_qa_data mount stayed attached. Before and after table checksums matched for the 30-case catalog, 30 embeddings, 40 evaluation vectors and empty approvals table. Offline evaluation worked inside the backend container.
- All 63 backend tests passed against Docker PostgreSQL and Redis. All 12 Playwright tests passed against the containerized dashboard. The in-container smoke test passed for REST, synthetic image, WebSocket upgrade and Redis session lifecycle. Backend dependency checks passed.

## Working functionality

- Next.js, TypeScript and Tailwind dashboard with requirement selection, keyword filters, semantic questions, fallback notices, ranked matches, test steps, expected results and empty states.
- FastAPI endpoints for requirements, case details, recommendations, liveness and readiness.
- Docker Compose PostgreSQL with pgvector enabled. A single JSONB snapshot holds nine requirements and 30 cases covering login, user management, permissions and validation. Keyword scoring uses no vectors.

## Phase 4.1 reliability

Replayed [three Phase 4 responses](evals/phase4-vision.json) through the server rules. Four failures with Active and five with Locked both gave Expected behaviour. Five with Active gave Potential defect. False warnings on the two healthy examples dropped from one to zero. These are regression results on the same observations. The revised extraction prompt has not been tested live.

All 63 Pytest tests passed with PostgreSQL and Redis, including 16 visual checks. The targeted Playwright test verified the healthy verdict without a defect label. The production build and TypeScript passed. Added container host overrides and a root Docker ignore file. The subsequent Docker build is recorded above.

## Phase 4 local verification (historical)

Redis and PostgreSQL are healthy in Docker Compose. Refresh the existing environment once with `.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt` and restart both app servers. New provider switches QA_ENABLE_LIVE and QA_ENABLE_VOICE default to zero. [Preview instructions and protocol](README.md#live-qa-assistant).

- Fixture Pytest passed 40 with seven integration skips. With TEST_POSTGRES=1 and TEST_REDIS=1 all 47 passed. Redis tests use isolated key prefixes. A disconnect test exposed interrupted cleanup. The finalizer now shields key deletion briefly and TTL provides a backstop.
- All 12 Playwright tests passed, including a local WebSocket connection, fresh consent, simulated permission denial, monitor rejection, explicit confirmation, provider failure, expiry and track cleanup. The dedicated demo defect state loaded correctly. Production build, TypeScript and pip check passed.
- The local browser session uses a direct socket owned by the dashboard. The demo and backend use an identical allowlisted PNG. Audio is optional and turn-based. EURI support was reviewed in public documentation only. Native picker behavior with a real shared tab, microphone hardware, provider quota, audio quality and vision accuracy have not been verified. No raw media or transcripts are stored by the app. No AWS resources were created.

## Phase 3.1 grounding and quality

Replayed all nine original drafts offline. The API now blocks three potential duplicates, five clarification cases and one conflict. Three further approved EURI chat calls reused cached vectors for Account Lockout, Team Invitations and Email Validation. The latter two were held out from Phase 3 generation. All seven outputs repackaged existing coverage. Five were eligible for human approval. No new tests were approved or saved. See the [comparative review](evals/phase31-review.md) and [raw messages](evals/phase31-live.jsonl). No new embedding calls or database migrations were needed.

Fixture Pytest passed 37 with two database skips. All 39 PostgreSQL tests and eight Playwright tests passed. TypeScript and the production build passed. Automated tests replay saved responses and mock the network.

## Phase 3 live review

Three approved gpt-4.1-mini calls covered REQ-001, REQ-005 and REQ-008 using cached vectors. All nine drafts passed structural validation and all 11 references were in scope. Review found two duplicates, one near duplicate and six drafts needing clarification or revision. No cases were approved or saved. See the [draft review](evals/phase3-live-review.md) and [original responses](evals/phase3-live.jsonl).

## Phase 3 verification

The Test Coverage Analysis panel shows retrieved evidence separately from optional EURI drafts. Phase 3 uses a fixed, read-only tool sequence and a separate human approval endpoint. The existing Docker database now has qa_approved_cases. For a new or upgraded database run `.\.venv\Scripts\python.exe -m apps.api.app.routes.coverage` once. See README for the chat opt-in and usage bounds.

- Production build and TypeScript checks passed. All seven Playwright tests passed, including review, approval and insufficient evidence.
- Fixture Pytest passed 26 and skipped two database tests. PostgreSQL Pytest passed all 28. The approval test used a temporary table and checked cross-requirement rejection, tampering and duplicate saves.
- The mocked evaluation verified all 24 source references across eight covered requirements and abstention on REQ-009. Nine invalid response variants were rejected. These checks evaluate application safeguards, not live model quality.
- Offline retrieval using the local cached EURI vectors found 29 of 30 labeled cases and no unrelated cases across nine requirements. REQ-002 missed TC-007. This includes a curated topic filter and is not a new held-out benchmark.
- The dashboard is still local and unauthenticated. Proposed gaps, risk judgments and expected results require review. Approved cases are listed separately and do not change the retrieval benchmark. Deployment remains unstarted.

## Local development restart from the repository root

Start Docker Desktop and use PowerShell. These commands assume the existing .env, virtual environment and installed npm packages. Skip services that are already running.

**Terminal 1 — database, Redis and API**

```powershell
docker compose --env-file .env -f infra/compose.yaml up -d --wait db redis
.\.venv\Scripts\python.exe -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8000 --reload
```

[Readiness](http://127.0.0.1:8000/health/ready) should report 30 cases. The volume persists between restarts. For a fresh volume, run `.\.venv\Scripts\python.exe -m apps.api.app.bootstrap` after Compose starts to create the extension and seed the catalog.

**Terminal 2 — web**

```powershell
npm.cmd --prefix apps/web run dev
```

**Terminal 3 — isolated dashboard** (after Next.js is ready)

```powershell
npm.cmd --prefix apps/web run dashboard
```

This opens [the dashboard](http://127.0.0.1:3000/) in a temporary Edge profile on Windows. Close that window to end the browser session. Stop the servers with Ctrl+C and use `docker compose --env-file .env -f infra/compose.yaml stop db redis` to stop the shared database and Redis when no other stack needs them.

## Phase 1 verification (historical)

| Check | Result |
| --- | --- |
| Pytest with fixtures | 6 passed |
| Same Pytest suite against seeded PostgreSQL | 6 passed |
| Playwright against Next.js development server | 3 passed, including hydration checks on initial load |
| Edge isolated dashboard smoke check | Loaded case details without hydration errors |
| Strict TypeScript and production build | Passed |
| npm audit including development packages | 0 reported vulnerabilities |
| Python pip check | No dependency conflicts. This checks compatibility only. |
| Git exclusions | git check-ignore verified .env, .venv, node_modules, .next, out, dist and test-results. No ignored paths were tracked. .env.example remains visible. |

Baseline from evals/labels.json — mean Recall@5 was 93.3% across eight covered requirements. All eight had a relevant result at rank one. The unrelated export requirement returned zero matches. The small corpus shares vocabulary with the test queries.

## Known issues and investigation

- The original browser profile may still show a hydration error. Next.js logged extra bis_skin_checked and bis_register attributes absent from the server response. Injecting them before hydration reproduced the error in Chromium. A clean profile did not. The dashboard launcher isolates the app from extension injection without changing personal browser settings or suppressing React diagnostics. To use the original profile, restrict the injecting extension's site access for 127.0.0.1 and reload. The exact extension was not independently confirmed.
- Explicit Next.js project roots resolved the unrelated parent lockfile warning. The Playwright NO_COLOR and FORCE_COLOR warning concerns terminal formatting. npm ls also listed extraneous sharp WASM support packages and helpers in the local installation. Use npm ci on a clean setup to reproduce the lockfile.
- The app is unauthenticated and intended for localhost only.

## Phase 2 verification (historical)

Used the existing virtual environment and Docker database. The seeded catalog matched the fixture. Created qa_embeddings without modifying the snapshot. Verified 30 persistent euri-embedding rows of 1,024 dimensions. All 30 mocked vectors were written to a temporary PostgreSQL table and discarded on disconnect.

| Query set | Keyword Recall@5 | EURI Recall@5 | Unrelated hits (keyword / EURI) |
| --- | --- | --- | --- |
| Original | 93.3% | 64.2% | 0 / 5 |
| Paraphrases | 31.7% | 85.0% | 0 / 5 |

The approved indexing batch took 6.38 seconds and the comparison batch took 6.89 seconds including database work. No retries or interactive requests were made. Token charges were not measured. Semantic retrieval found relevant results for all eight covered paraphrases but missed REQ-005 on the original set. Keyword missed four covered paraphrases. Keep keyword as default and validate the 0.30 cutoff on more unrelated examples before changing it.

- Fixture Pytest passed 10 with the Docker test skipped. PostgreSQL Pytest passed all 11. The SDK installation added httpx2 and resolved the Starlette warning.
- Production build including TypeScript passed. Playwright passed all four tests including mocked semantic scores and fallback.
- The API adapter checks response order, count, dimensions and vector validity. Tests exercise timeouts, invalid responses, throttling, server errors, incremental reindexing, stale content and revision checks.
- Keyword remains default. See [README.md](README.md#semantic-search) for the free baseline, approved indexing and evaluation commands and separate interactive opt-in.

Later phases have not started.

## Phase 2.1 retrieval optimization

The previous evaluation did not persist query vectors. PostgreSQL now caches the 40 evaluation vectors separately from the case index. Repeated offline comparisons require no API calls. The cache contains only curated evaluation texts, never interactive questions.

Each split contains 16 covered queries and four unrelated queries. Tuning uses the nine originals, nine paraphrases and two new negatives. The held-out split uses 16 new phrasings and four unrelated questions from evals/optimization.json. Both splits reuse the same eight covered requirement topics and case IDs from evals/labels.json. This tests wording changes within a small known catalog. Only texts are embedded. All methods rank the same query, without applying the dashboard's optional keyword filter.

On tuning data, sweep observed top-five cosine scores rounded to three decimals plus 1.0. Then fix the chosen cosine threshold and sweep integer keyword minimums for hybrid. Maximize mean per-query F1 over returned sets up to five, giving unrelated queries one point only for an empty list. Break ties by fewer false hits and then higher recall. The selected minima were 0.689 and 1. The semantic tuning objective rose from 0.476 at 0.30 to 0.619. Hybrid reached 0.756.

| Split | Method | Recall@5 | Precision@5 | MRR@5 | Unrelated hits |
| --- | --- | ---: | ---: | ---: | ---: |
| Tuning | Keyword | 62.5% | 46.2% | 0.703 | 0 |
| Tuning | Semantic | 53.2% | 36.2% | 0.708 | 0 |
| Tuning | Hybrid | 74.3% | 53.8% | 0.906 | 0 |
| Held-out | Keyword | 50.0% | 37.5% | 0.562 | 0 |
| Held-out | Semantic | 40.5% | 30.0% | 0.625 | 0 |
| Held-out | Hybrid | 55.4% | 41.2% | 0.688 | 0 |
| Held-out | Previous semantic 0.30 | 90.4% | 66.2% | 1.000 | 20 |

Average over covered queries only. Recall divides hits by relevant count, precision divides hits by five even for short lists, and MRR uses the reciprocal of the first relevant rank or zero for a miss. Unrelated hits count all returned cases across the four negatives. The stricter cutoff removes false hits on this sample at a substantial cost to recall. Hybrid recovers some relevant cases via lexical evidence. Keep keyword as default. More unrelated queries with overlapping vocabulary would strengthen validation.

Fixture Pytest passed 13 with one database skip. PostgreSQL Pytest passed 14 including mock cache reuse, filtering, ranking, metrics and fallback. Production build and all five Playwright tests passed. This benchmark predates Phase 3.
