# Architecture

This document explains how ResearchFlow AI is put together: the request lifecycle, the LangGraph workflow, the state that flows between nodes, the database model, the live-event contract, the security model and the scaling constraints.

---

## 1. System overview

```
Browser (Next.js)
  │  REST + JWT                ▲ SSE / WebSocket
  ▼                           │
FastAPI (routers, auth, rate limiting, validation, exports)
  │                           │
  ├── Workflow runner ────────┘  (asyncio background task per session)
  │      │
  │      └── LangGraph: plan → research → verify → analyze → write → qa
  │             │
  │             ├── LLM provider (OpenAI-compatible | demo engine)
  │             ├── Search provider (Tavily | demo)
  │             ├── Page extractor (httpx + BeautifulSoup, SSRF-guarded)
  │             └── Embeddings + in-memory vector index (dedupe / similarity)
  │
  ├── SQLAlchemy async ORM ──► PostgreSQL (or SQLite)
  ├── Cache ─────────────────► Redis (optional) | in-process
  └── Event bus (in-process pub/sub) ──► SSE and WebSocket endpoints
```

The backend is a single FastAPI process. Each research run is an asyncio background task registered in `app/services/runner.py`, so HTTP requests stay fast while the pipeline works.

---

## 2. Request lifecycle

1. `POST /api/research/start` validates the question and depth, enforces the per-user hourly budget, creates `research_sessions`, the `agents` rows for the chosen depth, the initial `agent_execution_logs` entry, and returns `201` immediately.
2. The runner spawns the workflow task (`app/graph/workflow.py`) with a `PipelineRuntime` (`app/graph/context.py`) holding the deadline, cancellation event, DB lock, token accounting and fallback record.
3. Every node writes its progress to the database and publishes an event on the bus.
4. The browser either polls `GET /research/{id}` or subscribes to `GET /research/{id}/stream`, which reconciles to the database on every meaningful event (source of truth = DB, not the stream).
5. `finalize_node` closes agents first, then marks the session `completed`, stores the quality summary and publishes the terminal event.

**Cancellation** sets `runtime.cancel_event`; every node and each research task calls `runtime.check()`, which raises `ResearchCancelled`, landing the session in `cancelled` with partial results intact. **Resume** restarts the workflow from the stored state — completed tasks and verified claims are not redone because nodes skip work already persisted (tasks already `completed`, claims already verified). **Recovery** on startup marks sessions that were mid-flight when the process died as resumable instead of leaving them "running" forever.

---

## 3. LangGraph workflow

```
        ┌────────┐
        │  plan  │
        └───┬────┘
            ▼
      ┌───────────┐        (parallel, bounded by semaphore)
      │ research  │◄──────────────────────┐
      └─────┬─────┘                       │
            ▼                             │
      ┌───────────┐                       │
      │  verify   │                       │
      └─────┬─────┘                       │
            ▼                             │
      ┌───────────┐   needs_more_research │
      │  analyze  ├───────────────────────┘
      └─────┬─────┘   (≤ MAX_ITERATIONS)
            ▼
      ┌───────────┐   qa failed, revisions left
      │   write   │◄──────────────────┐
      └─────┬─────┘                   │
            ▼                         │
      ┌───────────┐                   │
      │    qa     ├───────────────────┘
      └─────┬─────┘
            ▼
      ┌───────────┐
      │ finalize  │
      └───────────┘
```

Node responsibilities:

| Node | Writes | Emits |
| --- | --- | --- |
| `plan_node` | `sessions.plan`, `sessions.domain`, `research_tasks` (iteration 1) | `task_created`, `plan_created` |
| `research_node` | `research_sources`, `research_claims`, task results, agent counters | `source_found`, `claim_extracted`, `task_completed` |
| `verify_node` | `research_claims.status/confidence`, `claim_verifications` | `claim_verified` |
| `analyze_node` | `sessions.analysis`, follow-up tasks when gaps are found | `analysis_completed` |
| `write_node` | `research_reports`, `report_versions` | `report_generated` |
| `qa_node` | `sessions.quality`, revision request | `qa_completed`, `revision_requested` |
| `finalize_node` | session terminal state, agent completion, token totals | `session_status` |

### Bounded loops

- **Follow-up research**: at most `MAX_ITERATIONS` (2) extra rounds, each adding up to two subtasks from the critic.
- **QA revisions**: at most `MAX_REPORT_REVISIONS` (1) rewrite, skipped entirely for `quick` depth.
- **Hard deadline**: `SESSION_HARD_TIMEOUT_SECONDS` (900 s) enforced by `runtime.check()`.
- **Concurrency**: research subtasks run under a semaphore (`MAX_PARALLEL_RESEARCH`, raised in demo mode); DB writes are serialised through `runtime.db_lock` so SQLite and Postgres behave identically.

---

## 4. Workflow state

`ResearchState` is a `TypedDict` that travels between nodes; it is *not* the source of truth. Durable data lives in the database, and each node re-reads what it needs at the start. This avoids the classic bug where SQLAlchemy instances from a closed session silently fail to persist.

```python
session_id, user_id, question, depth, plan, tasks,
sources[], claims[], verifications[], analysis, report, qa,
qa_issues[], iteration, revisions, needs_research, fallbacks[]
```

The runtime object (`PipelineRuntime`) carries process-local concerns: deadline, cancel event, DB lock, token counter, fallback steps, LLM/search clients and the vector index.

---

## 5. Data model

```
users ──1:1── user_settings
  │
  └─1:N─ research_sessions ─┬─1:N─ research_tasks ─1:N─ agents (assignment)
                            ├─1:N─ agents
                            ├─1:N─ agent_execution_logs
                            ├─1:N─ research_sources ─1:N─ research_claims (via source_ids)
                            ├─1:N─ research_claims ─1:1─ claim_verifications
                            ├─1:1─ research_reports ─1:N─ report_versions
                            └─1:N─ shared_reports ─1:1─ research_reports
```

| Table | Key contents |
| --- | --- |
| `users` | email (unique), password hash, display name, timestamps |
| `user_settings` | preferences: depth default, notifications, provider hints |
| `research_sessions` | question, depth, status, stage, progress, plan, analysis, quality, token totals, iteration |
| `research_tasks` | subtask title/objective/keywords, status, assigned agent, findings summary, counters |
| `agents` | role, name, status, current task, started/completed timestamps, tokens, source/claim counts |
| `agent_execution_logs` | ordered, typed activity feed (level, event type, payload) |
| `research_sources` | title, URL (unique per session), publisher, publication/retrieval dates, snippet, extracted text, score, is_demo |
| `research_claims` | statement, status, confidence (0–1), source ids, task id, agent id, claim type |
| `claim_verifications` | verdict, confidence, explanation, supported-by/contradicts source indexes |
| `research_reports` | title, executive summary, Markdown body, sections, word count, version, status |
| `report_versions` | immutable snapshot per version with change note and author |
| `shared_reports` | opaque token, report id, expiry, revocation |

Isolation is enforced in the repository layer: every read/write helper takes a `user_id` or a session id that was itself resolved for the requesting user.

---

## 6. Evidence and citation integrity

Three rules make the output trustworthy:

1. **Claims are extracted from retrieved text only.** A finding without a valid `source_index` is dropped before it reaches the database.
2. **Verification is per claim.** The verifier sees the claim plus the cited passage and returns a constrained verdict enum; unknown verdicts collapse to `partially_supported`.
3. **Citations are sanitised at write time.** `_finalise_markdown()` removes any model-authored reference list, strips `[n]` markers that do not map to a stored source, and rebuilds the References block from the database (including demo markers). The model cannot invent a citation that survives.

Confidence values are model-reported support scores, not calibrated probabilities; the UI presents them as such.

---

## 7. Providers and fallbacks

| Concern | Live | Fallback |
| --- | --- | --- |
| LLM | `app/llm/openai_client.py` (JSON-mode chat, retries, timeout, token usage) | `app/agents/demo_engine.py` (deterministic, uses provided context) |
| Search | `app/search/tavily.py` | `app/search/mock.py` — `[DEMO]`-prefixed results, `is_demo=True` |
| Fetch | `app/search/extractor.py` — httpx + BeautifulSoup, SSRF guard, size cap | snippet-only when fetching is disabled or blocked |
| Embeddings | optional `sentence-transformers` | `hashing` embedder + NumPy cosine index |

Demo mode is decided globally (`settings.demo_mode`) and per call: if the live provider raises, the node records the fallback role, uses the deterministic output and continues instead of failing the session.

---

## 8. Live events

`app/services/events.py` implements an in-process pub/sub bus with per-session subscriber queues and a bounded backlog for late subscribers (so a client that connects mid-run still renders history).

- **SSE**: `GET /api/research/{id}/stream?token=<jwt>` — sends `event: <name>\ndata: <json>`, a `ping` every 15 s, and closes on terminal status.
- **WebSocket**: `GET /api/research/{id}/ws?token=<jwt>` — same payloads as JSON frames.

The frontend (`lib/use-research-stream.ts`) opens the stream, applies events optimistically for responsiveness, then debounces a full `GET /research/{id}` reconcile. If the stream drops it retries with backoff and falls back to polling; the database always wins.

---

## 9. Security model

| Area | Implementation |
| --- | --- |
| Authentication | JWT (HS256) bearer tokens, 7-day expiry, issued on register/login |
| Passwords | PBKDF2-SHA256, 390k iterations, per-user salt; constant-time compare |
| Authorization | Every session-bound query resolves the session for the current user first |
| Validation | Pydantic models everywhere; custom 422 handler with field-scoped messages |
| Rate limiting | Global per-IP (`RATE_LIMIT_PER_MINUTE`), auth endpoints (`AUTH_RATE_LIMIT_PER_MINUTE`), research starts per hour (`RESEARCH_RATE_LIMIT_PER_HOUR`) |
| Headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api` |
| CORS | Explicit origin allowlist from `CORS_ORIGINS` |
| SQL | ORM only, bound parameters, no string-built SQL |
| Retrieval | SSRF guard (scheme, host, private/link-local/loopback ranges, redirects), HTML stripped, 9k char cap, injection patterns neutralised, content wrapped in `<retrieved_data>` delimiters |
| Agent capability | No shell, no filesystem writes, no credential access; the LLM only returns JSON |
| Secrets | Environment only; `.env` git-ignored; no secrets in the frontend bundle except the public API URL |

---

## 10. Frontend structure

```
app/
  page.tsx                    landing
  (auth)/login|signup|forgot  auth flows
  dashboard/                  metrics, recent sessions
  research/new/               question + depth + source preferences
  research/[id]/              workspace: overview · agents · sources · evidence · analysis · report
  history/                    search, filter, compare, resume, delete
  settings/                   profile, password, preferences
  share/[token]/              public read-only report
components/                   app-shell, agent-workflow, activity-stream, sources-panel,
                              evidence-panel, report-panel, charts, ui primitives
lib/api.ts                    typed API client (JWT in memory/localStorage, error normalisation)
lib/use-research-stream.ts    SSE hook with reconcile + polling fallback
```

Server components fetch the initial session; client components own streaming, editing and export actions.

---

## 11. Scaling and known constraints

- **Single process**: the event bus and the runner's task registry are in-memory. Running multiple API replicas would split streams from their producers. Scale by adding a Redis pub/sub adapter for `event_bus` and a Redis-backed job queue for the runner.
- **Session affinity**: SSE connections should be sticky to the instance running the workflow.
- **Token budgets**: per-node checks (`runtime.budget_ok`) stop runaway spend; totals are stored on the session and per agent.
- **Cold start**: demo runs complete in roughly three seconds; live runs depend on provider latency and page fetches.
- **Storage growth**: extracted text is capped per source; pruning old `agent_execution_logs` is a scheduled job left to the deployment environment.

---

## 12. Repository layout

```
backend/
  app/
    api/routes/        auth, research, reports, settings, dashboard
    agents/            prompts, demo engine, text utilities
    core/              config, security, cache, rate limiting
    db/                models, enums, async session
    graph/             LangGraph workflow, runtime context, repository helpers
    llm/               provider abstraction (OpenAI-compatible, mock)
    rag/               embeddings and vector index
    search/            Tavily client, extractor, demo search
    services/          runner, event bus, report service, exports
  alembic/             migration environment and versions
  scripts/             smoke_pipeline.py
  tests/               API, pipeline, demo-engine, database and report tests
frontend/
  app/ components/ lib/ e2e/ tests/
docs/
  ARCHITECTURE.md
```
