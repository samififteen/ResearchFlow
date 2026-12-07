# ResearchFlow AI

**A multi-agent research assistant that plans a question, searches the web, verifies every claim against its source, and writes a cited report — live, end to end.**

ResearchFlow AI turns one research question into a finished, evidence-backed report. A LangGraph workflow drives six specialised agents (planner, researchers, verifier, critic, writer, QA) while the UI streams real agent activity as it happens. Nothing on screen is simulated: every status, source, claim and citation comes from actual pipeline state stored in the database.

---

**Live deployment:** [research-flow-six.vercel.app](https://research-flow-six.vercel.app) · API [researchflow-api.onrender.com](https://researchflow-api.onrender.com/health) · [OpenAPI docs](https://researchflow-api.onrender.com/docs)

The hosted instance currently runs in **demo mode** (deterministic sample sources, clearly labelled) because no provider keys are set on the server; add `OPENAI_API_KEY` and `TAVILY_API_KEY` there to switch it to live research.

---

## Highlights

- **Real multi-agent pipeline** — LangGraph state machine with parallel research subtasks, a fact-verification pass, a critical-analysis loop, report writing and bounded QA revision cycles.
- **Live activity stream** — Server-Sent Events (with a WebSocket fallback) push agent starts, sources found, claims extracted, verifications and QA results to the browser.
- **Citation integrity by construction** — the writer may only cite retrieved sources; citations outside the source list are stripped and the References section is rebuilt from the database, never from model output.
- **Claim-level evidence** — each extracted claim carries a verdict (`verified`, `partially_supported`, `unsupported`, `contradictory`), a confidence score and links back to the sources it came from.
- **Untrusted-input handling** — retrieved pages are sanitised, prompt-injection patterns are neutralised, and the fetcher blocks SSRF targets (private IPs, loopback, metadata endpoints).
- **Human-in-the-loop report editing** — in-place Markdown editing, version history, regeneration, export to Markdown/JSON/PDF, and public share links.
- **Graceful demo mode** — with no API keys the app runs a deterministic, clearly labelled sample pipeline (`[DEMO]` sources, `is_demo` flags) so the whole product is explorable offline.
- **Production concerns included** — JWT auth, per-user data isolation, rate limiting, request timeouts, retries, token accounting, cancellation, resumable sessions, Alembic migrations, Docker images, CI and security audits.

---

## Architecture

```
┌────────────────────────── Next.js 15 (App Router) ──────────────────────────┐
│ Landing · Auth · Dashboard · New research · Research workspace · History    │
│ Settings · Shared report      React 19 · Tailwind · Framer Motion · Recharts│
└───────────────┬───────────────────────────────────────▲─────────────────────┘
                │ REST (JSON, JWT)                      │ SSE / WebSocket
┌───────────────▼───────────────────────────────────────┴─────────────────────┐
│                             FastAPI backend                                  │
│  auth · research · reports · settings · dashboard · health                   │
│  rate limiting · security headers · validation · export (MD/JSON/PDF)        │
│                                                                              │
│  ┌──────────────────────── LangGraph workflow ─────────────────────────┐     │
│  │ plan → research(×N, parallel) → verify → analyze ─┬→ research       │     │
│  │                                                   └→ write → qa ─┬→ write│
│  │                                                                  └→ end │
│  └────────────────────────────────────────────────────────────────────────┘ │
│  providers: OpenAI-compatible LLM · Tavily search · page extractor ·        │
│             hashing embeddings + in-memory vector search · deterministic    │
│             demo engine (fallback on missing keys or provider failure)      │
└───────────┬──────────────────────────────┬──────────────────────────────────┘
            │                              │
      PostgreSQL / SQLite            Redis (optional cache)
```

Full details — graph nodes, state, data model, event contract, security model, scaling notes — are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### The agents

| Agent | Responsibility |
| --- | --- |
| **Planner** | Decomposes the question into one subtask per research agent, chooses the domain and strategy |
| **Researchers** (2–4, parallel) | Search, fetch pages, extract claims, attach each claim to its source |
| **Fact Verifier** | Cross-checks every claim against the cited passage and assigns a verdict and confidence |
| **Critical Analyst** | Finds contradictions, gaps and competing perspectives; can request follow-up research |
| **Report Writer** | Writes the report from verified claims only; revises when QA asks |
| **Quality Assurance** | Audits structure, citations, balance and clarity; scores 0–100 and can trigger one bounded revision |

---

## Tech stack

| Layer | Choice |
| --- | --- |
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Framer Motion, Lucide, Recharts, React Markdown |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, LangGraph / LangChain Core |
| Data | PostgreSQL 16 (SQLite fallback for local dev and tests), Redis (optional cache) |
| AI | Any OpenAI-compatible chat API, Tavily search, BeautifulSoup extraction, local embeddings + NumPy vector index |
| Ops | Docker + Compose, GitHub Actions (lint, tests, build, image builds, audits, deploy) |

---

## Quick start

### Option 1 — Docker Compose (everything at once)

```bash
cp .env.example .env          # optional: add OPENAI_API_KEY and TAVILY_API_KEY
docker compose up --build
```

- Web app: <http://localhost:3000>
- API docs: <http://localhost:8000/docs>

Compose starts PostgreSQL, Redis, the API (with migrations on boot) and the web app. Without API keys it boots straight into demo mode.

### Option 2 — Local development (no Docker)

You need Python 3.12+ and Node 20+ (Bun 1.1+ recommended for the frontend).

**Terminal 1 — backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env          # optional; defaults use SQLite + demo mode
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend**

```bash
cd frontend
bun install                      # or: npm install
bun run dev                      # or: npm run dev
```

Open <http://localhost:3000>, sign up with any email and an 8+ character password, and start a research run.

> The backend defaults to `sqlite+aiosqlite:///./researchflow.db`, so no database setup is required for local development. Set `DATABASE_URL` to point at PostgreSQL when you want to match production.

---

## Configuration

All settings are environment variables (see [`.env.example`](.env.example) for the annotated list). The ones that matter most:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | dev placeholder | JWT signing key — **must** be replaced in production |
| `DATABASE_URL` | `sqlite+aiosqlite:///./researchflow.db` | `postgresql+asyncpg://…` in Docker/production |
| `REDIS_URL` | empty | Enables shared cache and rate-limit counters |
| `OPENAI_API_KEY` | empty | Enables the live LLM provider |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Point at any OpenAI-compatible endpoint |
| `LLM_MODEL` | `gpt-4o-mini` | Model used by every agent |
| `TAVILY_API_KEY` | empty | Enables live web search |
| `FETCH_PAGE_CONTENT` | `true` | Fetch and extract full page text, not just snippets |
| `EMBEDDING_PROVIDER` | `hashing` | `hashing` (zero deps) or `sentence-transformers` |
| `MAX_AGENTS` / `MAX_ITERATIONS` / `MAX_REPORT_REVISIONS` | `6` / `2` / `1` | Hard pipeline bounds |
| `RATE_LIMIT_PER_MINUTE` | `120` | Global per-IP request budget |
| `RESEARCH_RATE_LIMIT_PER_HOUR` | `12` | Per-user research run budget |
| `FORCE_DEMO_MODE` | `false` | Force the sample provider even when keys exist |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API base URL baked into the frontend build |

### Demo mode

Demo mode activates automatically when the LLM or search key is missing, and also degrades gracefully per step if a live provider fails mid-run. In demo mode:

- search returns deterministic sample results marked `[DEMO]` with `is_demo = true`;
- every agent produces deterministic output from the retrieved text only;
- the UI labels the session as a demo, and the report marks demo sources as _(demo sample)_.

Demo mode is a fixture, not a mock of the UI: the pipeline, database writes, streaming and exports are exactly the same code paths as a live run.

---

## API overview

Base path `/api`. Interactive docs at `/docs`, OpenAPI schema at `/api/openapi.json`.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/auth/register` · `/auth/login` · `/auth/logout` | Account lifecycle, returns a JWT |
| `GET` / `PATCH` | `/auth/me` | Current profile |
| `POST` | `/auth/password` · `/auth/forgot-password` · `/auth/reset-password` | Credential management |
| `POST` | `/research/start` | Start a run (`question`, `depth`: quick · standard · deep) |
| `GET` | `/research` | Paginated session list with search and status filter |
| `GET` | `/research/{id}` | Full session: plan, agents, tasks, counters, analysis, quality |
| `POST` | `/research/{id}/cancel` · `/research/{id}/resume` | Stop or resume a run |
| `DELETE` | `/research/{id}` | Delete a session and everything under it |
| `GET` | `/research/{id}/agents` · `/tasks` · `/activity` | Monitoring data |
| `GET` | `/research/{id}/sources` · `/claims` | Evidence collected so far |
| `GET` | `/research/{id}/stream` | **SSE** live event stream (token via `?token=`) |
| `WS` | `/research/{id}/ws` | WebSocket alternative to SSE |
| `GET` | `/research/{id}/report` | Current report |
| `PUT` | `/reports/{id}` | Save a human edit (creates a new version) |
| `POST` | `/reports/{id}/regenerate` | Re-run writing from stored evidence |
| `GET` | `/reports/{id}/versions` | Version history |
| `GET` | `/reports/{id}/export?format=markdown\|json\|pdf` | Download |
| `POST` / `DELETE` | `/reports/{id}/share` · `/reports/{id}/share/{shareId}` | Public share links |
| `GET` | `/share/{token}` | Public report payload (no auth) |
| `GET` | `/meta` · `/settings` · `PUT /settings` | Provider status and user preferences |
| `GET` | `/dashboard/stats` | Aggregate counts for the dashboard |
| `GET` | `/health` | Liveness plus demo-mode visibility |

### Live events

`GET /api/research/{id}/stream` emits `text/event-stream` with named events:

`session_status` · `agent_started` · `task_created` · `task_completed` · `source_found` · `claim_extracted` · `claim_verified` · `analysis_completed` · `report_generated` · `qa_completed` · `revision_requested` · `log` · `ping`

---

## Data model

Twelve tables, all with primary keys, foreign keys, indexes and timestamps where relevant:

`users` · `user_settings` · `research_sessions` · `research_tasks` · `agents` · `agent_execution_logs` · `research_sources` · `research_claims` · `claim_verifications` · `research_reports` · `report_versions` · `shared_reports`

Every query is scoped by `user_id` (or by the owning session) so one account can never read another's sessions, sources, claims or reports. Migrations live in `backend/alembic/versions/`:

```bash
cd backend
alembic upgrade head       # apply
alembic downgrade base     # roll back
```

---

## Testing

```bash
# backend — 48 tests, providers mocked, no network or keys required
cd backend
ruff check app tests scripts
pytest -q

# frontend — unit tests, lint, production build
cd frontend
bun run test
bun run lint
bun run build

# end-to-end browser tests (needs the API + web app running)
cd frontend
bun run test:e2e
```

An end-to-end smoke check against a running API:

```bash
cd backend
python scripts/smoke_pipeline.py --base http://127.0.0.1:8000 --depth quick
```

---

## Deployment

The full walkthrough — including every environment variable, the free-tier caveats and a troubleshooting table — is in **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

- **Live**: frontend at <https://research-flow-six.vercel.app>, backend at <https://researchflow-api.onrender.com> (health: <https://researchflow-api.onrender.com/health>, docs: <https://researchflow-api.onrender.com/docs>). `FRONTEND_ORIGIN` and `CORS_ORIGINS` on Render are set to `https://research-flow-six.vercel.app`, and Vercel's `NEXT_PUBLIC_API_URL` is `https://researchflow-api.onrender.com`.

- **Backend → Render**: apply the root `render.yaml` Blueprint (**New → Blueprint**). It creates a Python web service rooted at `backend` plus a PostgreSQL 16 database, runs `alembic upgrade head` before `uvicorn app.main:app --port $PORT --proxy-headers`, generates `SECRET_KEY` and injects `DATABASE_URL`. Then set `CORS_ORIGINS`, `FRONTEND_ORIGIN`, `BACKEND_ORIGIN`, `OPENAI_API_KEY` and `TAVILY_API_KEY`. Any managed Postgres URL can be pasted as-is: `postgres://` is rewritten to `postgresql+asyncpg://` and a libpq `sslmode` parameter is translated for asyncpg.
- **Frontend → Vercel**: import the repo, set **Root Directory** to `frontend`, and set `NEXT_PUBLIC_API_URL` to the Render URL. It is inlined at build time, so redeploy after changing it.
- **CORS**: `CORS_ORIGINS` and `FRONTEND_ORIGIN` must match the Vercel origin exactly.
- **Docker fallback**: `backend/Dockerfile` and `frontend/Dockerfile` remain the self-hosted/Compose path (`docker compose up --build`).
- **CI/CD**: `.github/workflows/ci.yml` lints, tests, builds, builds both Docker images, runs `pip-audit` and `bun audit`, then deploys on `main` when `RENDER_DEPLOY_HOOK_URL` / `VERCEL_TOKEN` secrets exist.

---

## Security notes

- Passwords are hashed with PBKDF2-SHA256 (390k iterations); JWT access tokens are signed with `SECRET_KEY`.
- All request bodies are validated with Pydantic; responses never leak internals.
- SQL is exclusively through the ORM with bound parameters.
- Retrieved content is treated as untrusted: it is sanitised before reaching a model and wrapped in delimited context blocks; agents cannot execute shell commands or write files.
- Rate limits apply globally per IP and per user for research runs; SSE and WebSocket routes are exempt from the per-request limiter.
- Confidence scores are the model's own assessments of support, not calibrated probabilities — the UI labels them as such.

## Limitations

- Demo mode uses deterministic sample sources; it demonstrates the pipeline, not factual research.
- Verification quality depends on the cited passage; pages that block fetching fall back to search snippets.
- The in-process event bus and runner registry are single-instance. For horizontal scaling, move both to Redis pub/sub (planned) and run one worker per session.
- PDF export uses ReportLab and renders the Markdown structure, not the web typography.

---

## License

MIT. Free to reuse and adapt with attribution.
