# AI QA Copilot · 29 December 2026

**Phase 2.1 complete.** Phase 2 used two approved EURI batches. Phase 2.1 reused all 30 stored cases and used one approved batch of 40 synthetic query texts. Interactive usage remains opt-in. See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the roadmap and [README.md](README.md) for first-time installation.

## Working functionality

- Next.js, TypeScript and Tailwind dashboard with requirement selection, keyword filters, semantic questions, fallback notices, ranked matches, test steps, expected results and empty states.
- FastAPI endpoints for requirements, case details, recommendations, liveness and readiness.
- Docker Compose PostgreSQL with pgvector enabled. A single JSONB snapshot holds nine requirements and 30 cases covering login, user management, permissions and validation. Keyword scoring uses no vectors.

## Restart from the repository root

Start Docker Desktop and use PowerShell. These commands assume the existing .env, virtual environment and installed npm packages. Skip services that are already running.

**Terminal 1 — database and API**

```powershell
docker compose --env-file .env -f infra/compose.yaml up -d --wait
.\.venv\Scripts\python.exe -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8000 --reload
```

[Readiness](http://127.0.0.1:8000/health/ready) should report 30 cases. The volume persists between restarts. For a fresh volume, run `.\.venv\Scripts\python.exe -m apps.api.app.catalog.store` after Compose starts to create the extension and seed the catalog.

**Terminal 2 — web**

```powershell
npm.cmd --prefix apps/web run dev
```

**Terminal 3 — isolated dashboard** (after Next.js is ready)

```powershell
npm.cmd --prefix apps/web run dashboard
```

This opens [the dashboard](http://127.0.0.1:3000/) in a temporary Edge profile on Windows. Close that window to end the browser session. Stop the servers with Ctrl+C and use `docker compose --env-file .env -f infra/compose.yaml down` to stop the database.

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

Fixture Pytest passed 13 with one database skip. PostgreSQL Pytest passed 14 including mock cache reuse, filtering, ranking, metrics and fallback. Production build and all five Playwright tests passed. No Phase 3 work or cloud resources.
