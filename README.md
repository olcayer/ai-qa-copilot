# AI QA Copilot · Local MVP

Explore 30 synthetic cases for login, user management, permissions and validation. This unauthenticated teaching app runs on loopback only. Use synthetic keywords only. No AI credentials or cloud services are needed.

## Setup

Use PowerShell from the repository root with Python 3.12, Node.js 22, npm and Docker Desktop running Linux containers. Commands use the existing ignored virtual environment. On a fresh clone without one, first run `py -3.12 -m venv .venv`.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
npm.cmd --prefix apps/web ci
docker compose --env-file .env -f infra/compose.yaml up -d --wait
.\.venv\Scripts\python.exe -m apps.api.app.catalog.store
```

The example password is for this disposable local database only. Set any custom password before first startup. PostgreSQL initializes credentials once per volume. Set POSTGRES_PORT in .env if 5433 is occupied. The final command enables pgvector and replaces the demo catalog snapshot with data from `data/synthetic/catalog.json`. Repeat it after changing the fixtures.

## Run

Start FastAPI in one terminal from the root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Start Next.js in a second terminal from the root.

```powershell
npm.cmd --prefix apps/web run dev
```

For an extension-free dashboard, run `npm.cmd --prefix apps/web run dashboard` in a third terminal once Next.js is ready. This opens a temporary Edge profile on Windows or Chrome elsewhere. Close the window to end the session. If your usual browser reports a hydration mismatch with `bis_skin_checked`, see [PROGRESS.md](PROGRESS.md).

Open [the dashboard](http://127.0.0.1:3000). Select Email validation, enter **aliases**, and click **Search cases**. Select TC-026 to review its steps and expected result. Export reports intentionally has no matches.

Next.js proxies /api requests to FastAPI on port 8000. See [interactive API docs](http://127.0.0.1:8000/docs) for the paginated requirements list, test case lookup and recommendations. [Liveness](http://127.0.0.1:8000/health/live) checks the process. [Readiness](http://127.0.0.1:8000/health/ready) reads the catalog. For a 503, check Docker and repeat the seed command.

For a database-free demo only, set `$env:QA_FIXTURES='1'` before starting FastAPI to read the JSON file directly. Readiness then checks that file. Remove the override with `Remove-Item Env:QA_FIXTURES` and restart to use PostgreSQL. There is no automatic fallback.

## Test and build

Stop any running dev servers with Ctrl+C before building. Keep the seeded database running. Run from the root.

```powershell
.\.venv\Scripts\python.exe -m pytest -qs apps/api/tests
$env:TEST_POSTGRES='1'
.\.venv\Scripts\python.exe -m pytest -qs apps/api/tests
Remove-Item Env:TEST_POSTGRES
Set-Location apps/web
npx.cmd playwright install chromium --only-shell
npm.cmd run build
npm.cmd test
Set-Location ../..
```

The first Pytest run uses fixtures. The second checks database parity and runs the same tests against PostgreSQL. Playwright starts the API and built frontend if the ports are free, or reuses existing servers. Chromium checks ranking, case selection, filtering and the empty state.

## How ranking works

FastAPI loads the small read-only JSONB snapshot per request. The ranker in `apps/api/app/retrieval/keyword.py` splits the requirement title and description into unique lowercase tokens and removes common words. Each shared title token earns two points and each shared tag earns one. Zero scores are dropped. Optional keywords must all occur in the title, tags, area, steps or expected result. Ties use ascending case ID. The default returns five results. Scores are counts, not probabilities.

The Phase 1 baseline uses `evals/labels.json`. Across eight covered requirements the mean fraction of relevant cases returned in the top five was **93.3%**. Every first result was relevant. The single unrelated requirement returned zero results. This small synthetic benchmark shares vocabulary with the fixtures and does not measure paraphrase quality. pgvector is enabled for future work and unused by the ranker.

## Stop

Stop both application terminals with Ctrl+C. From the root, run the following to stop PostgreSQL while preserving its volume.

```powershell
docker compose --env-file .env -f infra/compose.yaml down
```
