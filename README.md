# AI QA Copilot · Local MVP

Explore 30 synthetic cases for login, user management, permissions and validation. This unauthenticated teaching app runs on loopback only. Use synthetic data only. Keyword Search runs without an API key. Semantic Search is optional and sends text to EURI when enabled.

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

For a database-free demo only, set `$env:QA_FIXTURES='1'` before starting FastAPI to read the JSON file directly. Readiness then checks that file. Remove the override with `Remove-Item Env:QA_FIXTURES` and restart to use PostgreSQL. A database outage still returns 503 in database mode. Fixture mode supports keyword retrieval only.

## Semantic and Hybrid Search

Keyword Search remains the default. Select Semantic Search or Hybrid Search, enter a synthetic question such as **What happens after too many incorrect password guesses?**, then click Search cases. An empty question uses the selected requirement. A typed question replaces that requirement for ranking. All input modes accept up to 80 characters.

POST /api/v1/recommendations accepts the original body plus optional method (`keyword`, `semantic` or `hybrid`). For example

```json
{"requirement_id":"REQ-001","method":"semantic","query":"Can another team read my records?","limit":5}
```

The response method identifies the actual ranker. Missing credentials, disabled calls, incomplete or stale vectors and provider failures return keyword matches with fallback=true. Fallback scores the same question as a requirement. Explicit keyword mode keeps the original all-words filter. A successful search with no qualifying candidates returns an empty list without invoking fallback.

Hybrid Search ranks the question independently by keyword and cosine similarity. After filtering, each list contributes 1 / (60 + rank) per case, with ranks starting at one. Reciprocal Rank Fusion (RRF) adds contributions for shared cases and breaks ties by case ID before applying the result limit. A strong keyword match can survive a low similarity score. RRF scores are useful only for ordering within a search.

Set QA_MIN_COSINE (default 0.689, range -1 to 1) for semantic and hybrid filtering and QA_HYBRID_MIN_KEYWORD (default 1, positive integer) for the hybrid keyword list in the root .env. Restart FastAPI after edits. Explicit keyword search and outage fallback retain the original keyword rules.

### Index and evaluate

Run these free commands after seeding to create the vector table and measure keyword retrieval.

```powershell
.\.venv\Scripts\python.exe -m apps.api.app.retrieval.manage init
.\.venv\Scripts\python.exe -m apps.api.app.retrieval.manage baseline
```

Keep EURI_API_KEY exclusively in the ignored root .env. Never place it in frontend configuration or commit it. Only after approving live EURI use, run these commands from the root.

```powershell
.\.venv\Scripts\python.exe -m apps.api.app.retrieval.manage index --approve-euri
.\.venv\Scripts\python.exe -m apps.api.app.retrieval.manage compare --approve-euri
```

Index batches up to 30 synthetic documents in one request. Repeat after changing and reseeding cases. Unchanged documents are skipped. Compare requires a complete index and caches synthetic evaluation vectors in qa_eval_vectors by model, dimensions and exact text. Only missing queries are embedded in one batch (up to 40 on a fresh database). Neither command enables interactive calls. To authorize live EURI interactive use separately, set QA_ENABLE_EURI=1 in .env and restart FastAPI. Each submitted semantic or hybrid search against a complete index can issue one live EURI request. Set it back to 0 and restart to disable. Keep the app on loopback.

The backend uses the [EURI embeddings endpoint](https://euron.one/euri/docs/models/euri-embedding) via the OpenAI Python SDK configured exclusively for https://api.euron.one/api/v1/euri with euri-embedding and 1,024 dimensions. EURI supports 1 through 1,024 dimensions. We use the default maximum and disable SDK retries and redirects. Each document contains area, title, tags, steps and expected result. PostgreSQL tracks case ID, revision, SHA-256 content hash, model and dimensions. Exact pgvector cosine similarity uses 1 minus cosine distance, descending, with case ID as tie-breaker. Scores are not probabilities.

### Phase 2.1 evaluation

To reproduce the comparison offline after caching, run the following command. It stops if vectors are missing and selects thresholds from the tuning set independently of interactive .env overrides.

```powershell
.\.venv\Scripts\python.exe -m apps.api.app.retrieval.manage compare
```

| Held-out method | Recall@5 | Precision@5 | MRR@5 | Unrelated hits |
| --- | ---: | ---: | ---: | ---: |
| Keyword | 50.0% | 37.5% | 0.562 | 0 |
| Semantic | 40.5% | 30.0% | 0.625 | 0 |
| Hybrid | 55.4% | 41.2% | 0.688 | 0 |
| Previous semantic cutoff 0.30 | 90.4% | 66.2% | 1.000 | 20 |

The new cutoff sacrifices recall to suppress unrelated results. Hybrid recovered some misses and led the three current modes. Keyword remains the default. See [PROGRESS.md](PROGRESS.md) for the tuning objective, labels and limitations.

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

The first Pytest run uses fixtures. The second checks database parity and runs integration checks against PostgreSQL, including a temporary vector table with mocked provider responses. Playwright intercepts semantic requests. Playwright starts the API and built frontend if the ports are free, or reuses existing servers. Chromium checks ranking, case selection, filtering and the empty state.

## How ranking works

FastAPI loads the small read-only JSONB snapshot per request. The ranker in `apps/api/app/retrieval/keyword.py` splits the requirement title and description into unique lowercase tokens and removes common words. Each shared title token earns two points and each shared tag earns one. Zero scores are dropped. Optional keywords must all occur in the title, tags, area, steps or expected result. Ties use ascending case ID. The default returns five results. Scores are counts, not probabilities.

The Phase 1 baseline uses `evals/labels.json`. Across eight covered requirements the mean fraction of relevant cases returned in the top five was **93.3%**. Every first result was relevant. The single unrelated requirement returned zero results. This small synthetic benchmark shares vocabulary with the fixtures and does not measure paraphrase quality. Keyword retrieval is independent of pgvector.

## Stop

Stop both application terminals with Ctrl+C. From the root, run the following to stop PostgreSQL while preserving its volume.

```powershell
docker compose --env-file .env -f infra/compose.yaml down
```
