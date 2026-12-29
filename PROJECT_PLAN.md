# AI QA Copilot

**Status as of 29 December 2026** — Phase 4.1 and local containerization are verified. Phase 5.4 uses a private-access EC2 lab. Managed staging and automated deployment remain planned. See [PROGRESS.md](PROGRESS.md) for restart commands, verification results and known issues.

EURI is the primary AI provider across the project. Use the OpenAI-compatible SDK only with https://api.euron.one/api/v1/euri and the server-side EURI_API_KEY. Never call the direct OpenAI API. Use euri-embedding at its default 1,024 dimensions for both indexing and retrieval. Verify future capabilities before choosing models.

## 1. Project requirements

Help a QA engineer find relevant test cases, identify coverage gaps and get live guidance while testing a synthetic application. Build one working workflow at a time so each AI capability can be evaluated independently.

### MVP

An engineer selects a synthetic requirement and receives ranked existing tests with source IDs, steps and expected results. Start locally with a small versioned fixture set, deterministic keyword ranking and a Next.js results page. This establishes a measurable baseline before introducing model costs or variability.

For example, selecting “Lock a demo account after five failed attempts” should surface the lockout test. Later releases should also suggest checking that four attempts leave the account unlocked. Clearly distinguish generated suggestions from stored tests.

### Target capabilities

- **Recommendations** — Use EURI embeddings, pgvector semantic search and retrieval-augmented generation (RAG) to explain matches and draft missing positive, negative and boundary cases. Let engineers review drafts before saving.
- **Agent tools** — Allow bounded searches, test lookups and coverage comparisons. Show which sources informed each suggestion.
- **Live assistance** — Support opt-in microphone input, spoken responses and screen sharing over WebSockets subject to EURI capability review. Provide visible sharing indicators, mute and stop controls.
- **Operations** — Automate tested Docker releases through GitHub Actions, ECR and ECS Fargate. Track reliability, latency and model usage with CloudWatch and Grafana.

### Constraints and safeguards

- Use synthetic QA content throughout fixtures, prompts, examples, evaluations and live demos. Exclude production exports, real customer details and unrestricted uploads. Start with curated scenario IDs.
- Keep the MVP on localhost. Require authentication, per-project authorization and encrypted transport before shared access. Keep provider secrets server-side. Apply request size, concurrency, rate and spend limits.
- Restrict live demonstrations to a dedicated synthetic demo tab and scripted QA speech. Require a local preview and confirmation before transmission. Reject unsupported capture surfaces. Voice and screen input can still expose incidental personal data, so use an isolated demo profile and quiet environment. Keep live mode disabled where these conditions cannot be met.
- Do not persist raw media or transcripts. Exclude prompts, screen content, tokens and credentials from logs. Review provider retention settings and data handling before enabling each integration.

## 2. System architecture

Use a modular FastAPI backend with one browser-facing origin. Separate components by responsibility so learners can replace a ranking method or model adapter without changing the UI.

```text
Browser (Next.js, TypeScript, Tailwind CSS)
    | HTTPS /                         | HTTPS /api/v1/* and WSS /api/v1/live/*
    v                                 v
Next.js web service              FastAPI service
                                  |-- Catalog and retrieval --> PostgreSQL + pgvector
                                  |-- Recommendations -------> EURI embeddings and generation
                                  |-- Agent tools -----------> Authorized catalog and retrieval
                                  |-- Session controls ------> Redis
                                  +-- Live gateway ----------> EURI vision, transcription and speech

Web and API services --> CloudWatch logs and metrics --> Grafana dashboards
```

### Data and request flow

1. **Catalog** — Seed synthetic projects, requirements and test cases with stable IDs, revisions, tags, preconditions, steps and expected results. Store requirement-to-test links separately for coverage reports. Keep evaluation labels out of model inputs.
2. **Indexing** — Embed each test case as a single document initially. Record its content hash, model, dimensions and revision. Re-embed changed cases and rebuild a separate index when models change. Switch only after evaluation. PostgreSQL keeps vectors and source records together.
3. **Retrieval** — Authorize the requirement, embed its text and rank current cases within the same project using cosine distance. Begin with exact search for the small corpus. Tune the result count and relevance threshold on labeled examples. Return an explicit no-match state for weak evidence.
4. **Generation** — Send only selected synthetic context to EURI. Validate structured drafts and check all citations against retrieved IDs. Treat retrieved text as untrusted data. If generation fails, display retrieved cases. If embeddings fail, label the keyword fallback.
5. **Tools** — Expose read-only search, fetch and coverage functions with typed arguments. Enforce project scope in the service, cap tool calls and elapsed time, and deny arbitrary SQL, shell access and external URLs. Saving a draft requires an explicit user action outside the agent.
6. **Live** A consented socket owns one five-minute synthetic lab session. Restrict browser origin and verify the captured demo tab locally. Submit only confirmed demo state IDs, scripted voice clips or a request to read the last next step. Recreate the demo PNG on the server. Use separate bounded EURI requests with no automatic sampling. Stop capture and cancel work on disconnect or expiry.
7. **Redis** — Add shared rate counters and expiring session metadata when needed. Keep active media streams in memory on the connected task. PostgreSQL remains authoritative. Fail closed if live session authorization cannot be checked.

## 3. Proposed folder structure

```text
ai-qa-copilot/
  PROJECT_PLAN.md
  apps/
    web/                    Next.js app, components, API client and media controls
    api/
      app/
        routes/             HTTP and WebSocket contracts
        core/               Configuration, identity and telemetry
        catalog/            Domain models and repositories
        retrieval/          Keyword ranking, embeddings and vector queries
        recommendations/    RAG, output validation and agent tools
        live/               Session lifecycle and streaming
        providers/          EURI adapters
      migrations/           PostgreSQL schema and pgvector changes
      tests/                Pytest unit and integration suites
  data/synthetic/           Versioned scenarios and seed records
  evals/                    Relevance labels, rubrics and baseline reports
  tests/e2e/                Playwright browser scenarios
  infra/                    Local Compose, AWS infrastructure and dashboards
  .github/workflows/        CI and release pipelines
  docs/                     Design decisions, learning notes and runbooks
```

Local deployment uses apps/web/Dockerfile and apps/api/Dockerfile with infra/compose.yaml. Standalone Next.js proxies browser REST and WebSocket traffic to backend:8000. Compose DNS resolves db:5432 and redis:6379. Health checks order startup and a non-overwriting bootstrap preserves the existing pgvector catalog. See [the Docker runbook](README.md#run-all-four-services-with-docker-desktop). Runtime secrets stay out of builds. The stack is local and unauthenticated.

## 4. Proposed API endpoints

Use JSON over HTTPS under `/api/v1` for application routes. Health probes sit outside the prefix. Derive access from the authenticated session and check ownership on every resource lookup.

| Method | Path | Purpose | Phase |
| --- | --- | --- | --- |
| GET | `/health/live`, `/health/ready` | Check process health and required dependencies separately | 1 |
| GET | `/requirements` | List paginated synthetic scenarios | 1 |
| GET | `/test-cases/{id}` | Read a case and its revision | 1 |
| POST | `/recommendations` | Accept requirement ID, keyword, semantic or hybrid method, optional query and bounded result count. Return ranked matches, ranking method and later cited drafts | 1–3 |
| GET | `/requirements/{id}/coverage` | List approved AI cases for the selected requirement | 3 |
| POST | `/requirements/{id}/coverage` | Retrieve bounded evidence and propose reviewable drafts | 3 |
| POST | `/recommendations/{id}/accept` | Save a reviewed draft using the draft ID and content deduplication | 3 |
| GET | `/live/demo/{state}` | Render an allowlisted synthetic login image | 4 |
| WS | `/live/ws` | Local socket with start, analyse, voice, speak and stop commands. No session token in the URL | 4 |

Return a stable error code and request ID. Distinguish invalid input, denied access, throttling and provider outages. Protect cookie-authenticated writes against CSRF. Keep credentials out of URLs. Document WebSocket event types, media formats and size limits before implementing live mode.

## 5. Implementation phases

| Phase | Deliverable | Exit criterion |
| --- | --- | --- |
| 1. Local MVP — complete | 30 synthetic tests, nine requirements, PostgreSQL, FastAPI keyword search and Next.js UI | Playwright verified selection, ranked results, details and no matches. Mean Recall@5 was 93.3% on eight covered requirements. |
| 2. Semantic search (complete) | EURI batch embeddings, versioned pgvector records, exact cosine search, labeled keyword fallback and UI selector | Compare keyword and vector ranking on the same held-out scenarios. Verify revision handling and fallback. Retain the baseline if semantic ranking underperforms. |
| 2.1. Retrieval optimization (complete) | RRF hybrid search, configurable relevance thresholds and cached evaluation queries | Compare recall, precision, MRR and unrelated hits on separate tuning and held-out queries. |
| 3. RAG and tools (local implementation) | Cited explanations, draft review, coverage tools and access controls | Reject unknown citations and unauthorized tool calls. Verify only approved drafts persist and retries create no duplicates. |
| 3.1. AI quality and grounding (complete) | Evidence review, duplicate and contradiction warnings, optional drafts and server approval gate | Block the nine historical unresolved drafts and compare with held-out generation. |
| 4. Live assistant (local implementation) | Redis session controls, capture preview and turn-based EURI vision and voice | Verify consent, interruption, permission denial, disconnect cleanup and session expiry with synthetic media. |
| 4.1. Live reliability (complete) | Deterministic validation of visual observations | Replay the recorded login states and handle ambiguous evidence. |
| Local containerization (complete) | Multi-stage non-root images, Docker Compose, persisted pgvector data and disposable Redis sessions | Start all four services with one command, exercise REST and WebSockets, and verify database checksums. |
| 5. AWS staging | Infrastructure as code, CI/CD and dashboards | Deploy to staging, pass smoke tests and demonstrate rollback and alert delivery. |
| 6. Release readiness | Load tests, security review, recovery exercises and operating guide | Meet agreed quality, latency and cost targets, restore a backup successfully and obtain release approval. Keep all QA content synthetic. |

Phase 4 uses documented EURI image analysis, file transcription and speech synthesis. Native bidirectional audio/video support was not established. See [the local protocol and limitations](README.md#live-qa-assistant). No live EURI requests were made for this implementation. The single-user socket design is limited to localhost.

Phase 3 uses a single-project, fixed tool sequence with hybrid retrieval, topic-scoped source lookup and EURI gpt-4.1-mini JSON generation. Only an explicit review endpoint may persist approved proposals. Source membership and schema checks are deterministic. Reviewers must verify the proposed behavior and gap. Authentication and project permissions remain prerequisites for shared access. Further live calls require separate authorization.

Phase 2.1 selected a cosine minimum of 0.689 and a hybrid keyword minimum of 1. Hybrid held-out Recall@5 was 55.4%, Precision@5 was 41.2% and MRR@5 was 0.688 with zero hits on four unrelated queries. The old semantic cutoff retrieved more relevant cases but produced 20 unrelated hits. Keep keyword as default and validate on more topics before generalizing.

The original Phase 2 benchmark uses the original nine requirements and nine paraphrases with the same relevance labels. Keyword Recall@5 measured 93.3% and 31.7% respectively. Mocked tests verified all 30 vector writes, stale record handling and fallback. EURI scored 64.2% and 85.0% respectively. Keep keyword as default because it performed better on original requirements and avoided the five false matches per unrelated query at the provisional 0.30 threshold. See [PROGRESS.md](PROGRESS.md).

For each phase, record the design choice, a reproducible demo, observed failures and evaluation results. Verify current provider contracts, regional availability and quotas before integration.

## 6. Testing strategy

- **Pytest unit tests** cover deterministic ranking, validation, permissions, tool limits, timeouts and media cleanup. Use fake clocks and provider adapters.
- **Integration tests** exercise real disposable PostgreSQL with pgvector and Redis, migrations, project isolation, stale vectors, TTL expiry and WebSocket cancellation. Simulate provider throttling, malformed responses and slow streams.
- **Playwright** covers the main user journeys, keyboard navigation, loading and error states, draft approval and live controls using synthetic media. Manually check browser capture prompts and audio quality before release.
- **AI evaluation** uses a versioned held-out set with paraphrases, boundary conditions, unrelated requirements and adversarial instructions. Track Recall@5, first relevant result rank, false matches on unrelated queries, citation validity and reviewer-rated usefulness. Compare retrieval methods against the same baseline. Require zero invalid citations in displayed results and zero cross-project disclosures in tests.
- **Performance and resilience** measure p95 retrieval latency, time to first spoken reply, concurrent sessions, dropped frames and cost per scenario. Establish budgets from staging measurements before release. Exercise task restarts and provider outages.
- **CI policy** runs deterministic tests without cloud AI credentials. Run separately approved, budget-limited provider checks using synthetic inputs only. Block releases on failed critical journeys, access-control regressions or unresolved critical findings.

## 7. Phase 5.4 single-host AWS lab

The approved demonstration runs prebuilt amd64 images with Compose on one Stockholm t3.small in Standard CPU credit mode. CloudFormation manages one encrypted 16 GiB gp3 root volume, the instance, launch template, Session Manager role and a security group with no inbound rules. A temporary, automatically assigned public IPv4 address provides outbound HTTPS. Access is through IAM-authorized Session Manager forwarding only. Use a local browser on port 13001. Do not expose the unauthenticated application.

The launch bundle contains the prebuilt images, a checksum-verified Compose binary, adapted Compose configuration and only the validated fixture and matching case and query vectors. Never include local credentials, approvals, media or transcripts. Transfer through a private temporary bucket and remove the object and bucket after verification. Database credentials are generated on the host. EURI is disabled. A systemd timer requests shutdown two hours after each boot and EC2 stops the host. The sole data volume survives stops and is deleted on termination.

This is a disposable single-user lab with no high availability or managed backups. It does not authorize the managed architecture or automated publishing. See README.md for stop, restart and deletion.

## 8. Future managed AWS deployment strategy

1. **Provision reproducibly** using versioned infrastructure as code with separate staging and production environments. Place a public Application Load Balancer in front of private ECS Fargate web and API services. Terminate TLS with ACM and route API and WebSocket paths to FastAPI. Restrict task ingress to the load balancer and control outbound provider access.
2. **Protect state** using private RDS PostgreSQL with a verified pgvector-compatible engine version and ElastiCache for Redis with encryption in transit and at rest. Restrict database and cache access to authorized workloads. Enable backups, point-in-time recovery and restore drills. Use Secrets Manager and separate least-privilege task and execution roles.
3. **Build in GitHub Actions** on reviewed changes. Run linting, type checks, tests, migration checks and dependency scans. On protected branch merges, authenticate to AWS using OIDC with repository and environment restrictions. Build and scan both images, push immutable commit tags to ECR and record image digests.
4. **Release safely** by running backward-compatible migrations once as a dedicated ECS task. Stop on failure. Update staging services by digest, wait for health checks and run synthetic smoke tests. Promote the same digests through a protected production environment. Enable ECS deployment circuit breaker rollback and retain the previous task definitions. Defer destructive schema changes until the rollback window closes.
5. **Operate live sessions** with aligned load balancer idle timeouts and application heartbeats. Drain tasks during deployments, notify affected clients and require consent on reconnect. Scale API tasks using active connections and resource utilization. Scale web tasks independently.
6. **Observe and control costs** with redacted structured logs, retention limits and CloudWatch alarms for errors, latency, unhealthy tasks, database saturation and abnormal disconnects. Connect Grafana to CloudWatch through a read-only role. Track model usage and AWS budgets, configure alerts and document how to disable live mode independently.

Before provisioning, agree on AWS region, monthly budget, expected concurrency, identity provider, retention periods and recovery objectives. No deployment is authorized by this plan.
