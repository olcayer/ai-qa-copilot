# AI QA Copilot · 28 December 2026

**Phase 1 complete.** Local, synthetic data only. No model integrations or cloud resources. See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the roadmap and [README.md](README.md) for first-time installation.

## Working functionality

- Next.js, TypeScript and Tailwind dashboard with requirement selection, keyword filters, ranked matches, test steps, expected results and empty states.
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

## Verification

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
- Starlette warns that TestClient support for httpx is deprecated. The pinned test stack passes. Evaluate the recommended httpx2 migration before upgrading Starlette.
- Explicit Next.js project roots resolved the unrelated parent lockfile warning. The Playwright NO_COLOR and FORCE_COLOR warning concerns terminal formatting. npm ls also listed extraneous sharp WASM support packages and helpers in the local installation. Use npm ci on a clean setup to reproduce the lockfile.
- The app is unauthenticated and intended for localhost only.

## Phase 2 next steps · pending approval

1. Add held-out paraphrases and unrelated queries, then rerun the keyword baseline on that set.
2. Design a provider adapter and versioned vector records with case IDs, content hashes, model, dimensions and revision.
3. Compare exact cosine retrieval in pgvector against keyword scores on identical examples. Measure Recall@5, first relevant rank, false matches, latency and cost.
4. Test stale records, provider outages and keyword fallback before deciding whether to switch the default. No Phase 2 implementation has started.
