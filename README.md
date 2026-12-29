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
.\.venv\Scripts\python.exe -m apps.api.app.routes.coverage
```

The example password is for this disposable local database only. Set any custom password before first startup. PostgreSQL initializes credentials once per volume. Set POSTGRES_PORT in .env if 5433 is occupied. The catalog command enables pgvector and replaces the demo catalog snapshot with data from `data/synthetic/catalog.json`. Repeat it after changing the fixtures. The last command creates the approved-case table. For an existing Phase 2 database, run only that last command once.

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

## Test Coverage Analysis

Select a synthetic requirement and choose **Analyse coverage**. This uses the selected requirement, independent of the explorer filter. Expand existing cases to see their stored steps and expected results. Try Account lockout for evidence or Export reports for insufficient context. A disabled provider still allows evidence review.

Chat is off by default. After authorizing live usage, set `QA_ENABLE_CHAT=1` in the ignored root .env alongside EURI_API_KEY and restart FastAPI. The [EURI chat service](https://euron.one/euri/docs) uses `gpt-4.1-mini` through the existing EURI base URL. One analysis can issue one chat request, plus one embedding request only if the synthetic query vector is absent and QA_ENABLE_EURI=1. There are no automatic retries. Neither page load nor approval calls EURI.

The backend runs a fixed sequence of read-only tools in apps/api/app/coverage.py.

1. `search_test_cases` uses Hybrid Search with the existing index and cached requirement vectors when available. A catalog tag mapping narrows evidence to the selected topic. At most five cases qualify. Keyword fallback is labeled.
2. `get_test_case_details` returns only retrieved IDs, titles, revisions, steps and expected results. Other IDs are rejected.
3. `analyse_test_coverage` uses this evidence and the requirement as RAG context. The model may return zero to three proposals across positive, negative and boundary categories with steps, proposed result, risk, recommendation and source IDs. The server validates the entire response before displaying drafts. No evidence means no generation. Errors leave retrieved cases visible.

### Phase 3.1 review decisions

A response with no proposals is valid. An empty result does not prove complete coverage. Open **Check cited evidence** to compare proposed steps and outcomes. Unknown citations and malformed payloads invalidate the response.

| Dashboard label | Interpretation | Can approve |
| --- | --- | --- |
| Evidence-supported draft | Independent paired regression checks reproduced from two distinct sources | Yes, after review |
| Potential duplicate | Overlap with a stored test, an approved case for this requirement or another draft in this response | No |
| Requires clarification | Unverified rule, action, value, outcome or recommendation | No |
| Unsupported or contradictory suggestion | Conflicting access decisions or timing | No |

Only exact combinations of source titles, steps and outcomes with an independent-check instruction can pass. A single copied test is a duplicate. Pairs explicitly reuse existing checks and do not constitute new coverage. Run each component separately. New free-form scenarios are questions for a reviewer. Resolve the requirement and update the source catalog before regenerating. The API checks the server-held decision and source revisions at approval. Risk and category labels remain model judgments.

The offline matcher compares normalized titles, keyword Jaccard overlap at 0.65 and QA concepts such as revocation and expiry. It uses no additional embedding requests. These heuristics can miss paraphrases. See the [Phase 3.1 evaluation](evals/phase31-review.md) for the nine-draft replay and live held-out review.

Existing behavior is represented only by stored evidence. Drafts are hypotheses. ID checks establish citation membership, not whether a suggestion is correct. Review the source text, proposed behavior, risk and possible duplication. **Approve and save** persists one selected draft. Approved cases reappear under that requirement on reload and remain separate from the original search and evaluation corpus.

| API under /api/v1 | Purpose |
| --- | --- |
| GET /requirements/{id}/coverage | List approved cases without generation |
| POST /requirements/{id}/coverage | Run analysis for a curated ID |
| POST /recommendations/{draft_id}/accept | Accept only the server-held draft with JSON `{"approved":true,"requirement_id":"REQ-001"}` |

The dashboard sends `X-QA-Review: 1` on both POSTs. Foreign browser origins are blocked. Run a single local API worker. Draft IDs expire after 15 minutes, eviction from the 150-entry buffer or a restart. The approval endpoint rechecks evidence and deduplicates identical saved content. Fixture mode cannot save. This local demo has no user accounts or shared-project authorization.

Run `.\.venv\Scripts\python.exe -m pytest -q apps/api/tests/test_coverage.py` for mocked chat contract, grounding, refusal and validation checks. Enable TEST_POSTGRES as below for approval persistence tests using a temporary table.

## Live QA Assistant

This is a local, turn-based testing lab. [EURI's API documentation](https://euron.one/euri/docs) describes image input through image_url, gpt-4.1-mini vision and streamed chat text. [EURI Transcription](https://euron.one/euri/docs/models/euri-transcription) accepts completed WebM files. [EURI Speech](https://euron.one/euri/docs/models/euri-speech) synthesizes speech. The reviewed documentation did not establish a native bidirectional audio/video session API. The app therefore uses individual HTTP requests to EURI, returning complete results over a local WebSocket. It does not stream live video, listen continuously or provide live captions.

### Phase 4.1 visual decisions

Vision extracts only `attempts` (integer) and `status` (Active or Locked). The server evaluates REQ-001 for a fresh synthetic sequence before timeout. Zero through four failures should show Active and five should show Locked. A match gives **Expected behaviour**. A mismatch gives **Potential defect** and a verification step. Missing, conflicting, ambiguous or out-of-range readings give **Insufficient evidence** and request a clearer image. The demo state identifier and model-generated warnings do not determine the verdict.

After four failures, check valid credentials (TC-002) or choose the boundary question to test the fifth failure (TC-001). After five, verify valid credentials remain blocked (TC-003). A screenshot alone cannot prove backend enforcement. A confidently misread field can still cause a wrong verdict.

Replay the three recorded observations and ambiguity tests offline with `.\.venv\Scripts\python.exe -m pytest -q apps/api/tests/test_visual.py`.

### Docker preparation

Local defaults are unchanged. A future API container on the Compose network can use POSTGRES_HOST=db, POSTGRES_PORT=5432, REDIS_HOST=redis and REDIS_PORT=6379. Set these in the API container only. The current root .env ports are host mappings. For a web image set API_ORIGIN=http://api:8000 at Next.js build time for HTTP rewrites. The browser socket still targets the host loopback port 8000. The root .dockerignore excludes local credentials and build artifacts. Compose currently runs only PostgreSQL and Redis.

### Run the local preview

Use the setup and startup commands above. For an existing Phase 3 checkout, refresh Python dependencies in the existing virtual environment, start Compose and restart FastAPI. No catalog reseed is required. Redis runs on 127.0.0.1:6380 by default. Change REDIS_PORT in the root .env for a port conflict. If Redis is unavailable, live sessions fail closed and the explorer remains independent.

1. In an isolated Chromium profile, open the dashboard at http://127.0.0.1:3000. In **Live QA Assistant**, open **synthetic QA Lab** in its own tab. Choose Four failures, Fifth failure or Simulate defect. The simulated defect shows an active account after five failures.
2. Return to the dashboard, consent and start a session. Choose **Share demo tab** and select only the QA Lab browser tab. Display capture requires browser permission and Capture Handle support. Windows, monitors, unrelated tabs and unverifiable sources are rejected.
3. Review the local tab preview and the separate image that would be analysed. The demo uses a fixed 800 by 400 PNG per state. Only the verified state identifier and selected question cross the socket for image analysis. FastAPI recreates the same PNG from the allowlist. The desktop, browser chrome, notifications, arbitrary uploads and raw captured frames cannot be sent through the image operation. Changes outside the synthetic panel cannot be diagnosed.
4. Live provider calls default to off. After approval and review of provider retention, set QA_ENABLE_LIVE=1 with EURI_API_KEY in the ignored root .env and restart FastAPI. Choose a question and explicitly confirm each image. The assistant separates visible evidence, possible defects and the next check. Compare against TC-001, TC-002 and TC-003. A screenshot cannot establish server behavior. No defect is filed automatically.
5. Optional voice also requires QA_ENABLE_VOICE=1. In a quiet room, record only a listed English question for up to four seconds. Listen locally, discard or confirm sending the WebM clip. Only a recognized scripted question is selected. Confirm the image separately. **Read next check** requests WAV audio for the last suggested step. Each action uses a separate call. A microphone may pick up bystanders. Do not send clips containing anything else.
6. Stop sharing to release the screen or discard to stop recording. **Stop session** stops tracks, clears the UI and cancels pending local work. Disconnect, page exit and expiry also stop the session. Starting again requires fresh consent. A request already received by EURI may still consume quota.

### Protocol and limits

The Next.js client connects directly to ws://127.0.0.1:8000/api/v1/live/ws from localhost or 127.0.0.1 on port 3000. Only loopback use is intended. The socket owns a single non-resumable session. Origin checks do not authenticate users. Do not expose these ports to a network.

- Send the text `start` within eight seconds. The server returns `started` with flags, lifetime and allowance. Then send JSON with type `analyse`, `voice` or `speak` and explicit `confirm: true`. Send `{"type":"stop"}` to end. Replies include `working`, `guidance`, `command`, `speech` and `error`. Close codes include 4001 for expiry, 1008 for invalid commands and 1011 for Redis failure.
- Sessions last five minutes with six provider operations, one in flight, a shared five-second cooldown and a shared 12-operation window lasting ten minutes from the first call. Failed provider attempts consume allowance. No automatic retries. The server limits each operation to 25 seconds, commands to 130,000 characters, WebM clips to 96,000 bytes and vision output to 300 tokens.
- Redis holds expiring counters only, with disk persistence disabled. Restarting Redis clears counters and invalidates sessions. The app keeps media and transcripts out of logs and storage. Temporary previews, audio and the last response are held in memory. EURI data handling is separate. All external operations remain unverified against a live account.

## Test and build

Stop any running dev servers with Ctrl+C before building. Keep the seeded database and Redis running. Run from the root.

```powershell
.\.venv\Scripts\python.exe -m pytest -qs apps/api/tests
$env:TEST_POSTGRES='1'
$env:TEST_REDIS='1'
.\.venv\Scripts\python.exe -m pytest -qs apps/api/tests
Remove-Item Env:TEST_POSTGRES, Env:TEST_REDIS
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

Stop both application terminals with Ctrl+C. From the root, run the following to stop Redis and PostgreSQL while preserving the catalog volume.

```powershell
docker compose --env-file .env -f infra/compose.yaml down
```
