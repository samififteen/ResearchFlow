# Deployment — Vercel (frontend) + Render (backend)

This is the production path for ResearchFlow AI:

```
Browser ──► Vercel (Next.js, frontend/) ──► Render web service (FastAPI, backend/) ──► Render PostgreSQL
                                                    │
                                                    └─► OpenAI-compatible LLM + Tavily
```

The two hosts are independent: Vercel serves the UI from the edge, and every
`fetch`, SSE connection and PDF download goes straight to the Render URL. The
only coupling is a URL and the CORS allow-list, so deploy the backend first.

Everything below is done from the Render and Vercel dashboards. No Cloudflare,
Docker or self-managed server is involved.

---

## 0. Prerequisites

1. This repository pushed to GitHub (`origin` → `https://github.com/samififteen/ResearchFlow`).
2. A [Render account](https://render.com) and a [Vercel account](https://vercel.com), both connected to GitHub.
3. An LLM API key (OpenAI or any OpenAI-compatible gateway) and a [Tavily](https://tavily.com) key.
   Without them the API starts in **demo mode** — clearly labelled sample fixtures,
   never simulated agent activity — so the deploy still works.

---

## 1. Backend on Render

### 1.1 Blueprint (recommended)

`render.yaml` in the repository root describes the whole backend: one Python web
service plus one PostgreSQL 16 database, with the migration and start commands
already wired.

1. Render dashboard → **New → Blueprint**.
2. Pick the repository. Render reads `render.yaml` and shows `researchflow-api` + `researchflow-db`.
3. Leave the plan as **Free** (or pick a paid instance — see §5.1), then **Apply**.
4. Render creates the database, generates `SECRET_KEY`, builds, and then runs
   `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`.
5. Wait for the deploy log to end with `ResearchFlow AI ready …`, then open
   `https://<service-name>.onrender.com/health`. It should return:

   ```json
   { "status": "ok", "app": "ResearchFlow AI", "environment": "production", "demo_mode": true }
   ```

   `demo_mode` is `true` until both provider keys are set (§1.3).

Copy the service URL — it is `NEXT_PUBLIC_API_URL` for the frontend.

### 1.2 Manual service (if you prefer not to use the Blueprint)

| Setting | Value |
| --- | --- |
| Type | Web Service |
| Runtime | Python 3 |
| Root Directory | `backend` |
| Build Command | `pip install --upgrade pip && pip install -r requirements.txt` |
| Start Command | `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers` |
| Health Check Path | `/health` |

Then create a **PostgreSQL** instance (same region) and paste its **Internal
Database URL** into `DATABASE_URL`. The internal URL is the right choice: it
stays inside Render's private network, so no TLS parameter is involved.

> The connection string is normalised at startup (`backend/app/core/config.py`).
> `postgres://` and `postgresql://` are rewritten to `postgresql+asyncpg://`, and a
> libpq `sslmode` parameter is removed and applied to asyncpg as `ssl=True`. You can
> therefore paste the URL exactly as Render (or any managed provider) gives it to you.

### 1.3 Environment variables

Blueprint-managed values are created for you. These are the ones to fill in
**Dashboard → researchflow-api → Environment**:

| Key | Value |
| --- | --- |
| `FRONTEND_ORIGIN` | `https://<your-app>.vercel.app` |
| `CORS_ORIGINS` | `https://<your-app>.vercel.app` (comma-separate extra origins) |
| `BACKEND_ORIGIN` | `https://<service-name>.onrender.com` |
| `OPENAI_API_KEY` | your key |
| `TAVILY_API_KEY` | your key |

Optional, with defaults that already work:

| Key | Default | Why you might change it |
| --- | --- | --- |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Point at an OpenAI-compatible gateway instead |
| `LLM_MODEL` | `gpt-4o-mini` | Stronger model for better analysis, slower and pricier |
| `LLM_TIMEOUT_SECONDS` | `90` | Raise for slow gateways |
| `MAX_AGENTS` / `MAX_ITERATIONS` | `6` / `2` | Bound the cost of one research session |
| `RESEARCH_RATE_LIMIT_PER_HOUR` | `12` | Per-user cap; the free instance is small |
| `REDIS_URL` | unset | Set it to share cache and rate-limit counters across instances |
| `FORCE_DEMO_MODE` | `false` | `true` forces the labelled demo pipeline even with keys present |

Saving an environment variable redeploys the service automatically.

### 1.4 Verification

```bash
curl -fsS https://<service-name>.onrender.com/health
curl -fsS https://<service-name>.onrender.com/api/meta
open https://<service-name>.onrender.com/docs     # OpenAPI UI
```

`/docs` is enabled in production on purpose — it is the fastest way to confirm a
deploy. Remove `docs_url` from `backend/app/main.py` if you would rather not expose it.

---

## 2. Frontend on Vercel

1. Vercel dashboard → **Add New → Project** → import the same repository.
2. **Framework Preset**: Next.js (auto-detected).
3. **Root Directory**: `frontend` — this is required. The repository root is not a
   Next.js app, and the build fails with *"No Next.js version detected"* if it is left empty.
4. **Build & Output Settings**: leave the defaults (`bun install --frozen-lockfile`,
   `bun run build`). Vercel detects `frontend/bun.lock` and uses Bun; if the build log
   shows `npm install` instead, set **Install Command** to `bun install --frozen-lockfile`
   and **Build Command** to `bun run build`.
5. **Environment Variables**:

   | Key | Value | Environments |
   | --- | --- | --- |
   | `NEXT_PUBLIC_API_URL` | `https://<service-name>.onrender.com` | Production, Preview, Development |

6. **Deploy**.

> `NEXT_PUBLIC_*` values are inlined into the JavaScript bundle **at build time**.
> Changing `NEXT_PUBLIC_API_URL` needs a redeploy (Deployments → ⋯ → Redeploy), not
> just a variable save. It must be `https://` — the browser blocks a mixed-content
> request from an HTTPS page to an HTTP API.

`output: "standalone"` in `frontend/next.config.mjs` is skipped when Vercel builds
(`VERCEL=1`), because Vercel supplies its own output layout; the Docker image still
gets the standalone server it expects.

### 2.1 Close the CORS loop

Once the Vercel URL exists, set it on Render and let the service restart:

```
FRONTEND_ORIGIN=https://<your-app>.vercel.app
CORS_ORIGINS=https://<your-app>.vercel.app
```

Origins are matched exactly, including the scheme and with no trailing slash.
Preview deployments get a *different* hostname per branch
(`<project>-git-<branch>-<team>.vercel.app`); add one of those to the comma-separated
list when you want to exercise a preview against the production API, or point the
preview's `NEXT_PUBLIC_API_URL` at a second Render service.

### 2.2 Verification

1. Open the Vercel URL — the landing page renders with the editorial styling.
2. **Sign up** with any email and password (minimum 8 characters). The token is kept in
   `localStorage` under `researchflow.token`.
3. Start a research session. With provider keys set you get live sources, claims,
   verification verdicts, report and QA score; without them every artefact is marked
   as demo data.
4. Open DevTools → Network. Any CORS failure appears as a blocked request on the
   `/api/*` call itself; the fix is always the two Render variables above.

---

## 3. Optional: deploy from CI

`.github/workflows/ci.yml` already lints, tests, builds both images and audits
dependencies. Its `deploy` job runs on `main` only, and only for the secrets that exist:

| Secret | Where to get it |
| --- | --- |
| `RENDER_DEPLOY_HOOK_URL` | Render → researchflow-api → Settings → Deploy Hook |
| `VERCEL_TOKEN` | Vercel → Account Settings → Tokens |

With `VERCEL_TOKEN` set, remember the project must already have been linked once
(Root Directory `frontend`), otherwise the CLI deploy targets the wrong app. For a
first deploy, use the dashboards in §1 and §2 and add the secrets afterwards.

---

## 4. What the deploy actually runs

| Concern | Where it is handled |
| --- | --- |
| Schema | `alembic upgrade head` in the start command; `init_db()` also creates missing tables on boot |
| Interrupted sessions | `recover_interrupted_sessions()` in the FastAPI lifespan marks running sessions resumable after a restart |
| Live status | `GET /api/research/{id}/stream` (SSE, token in the query string) — works through Render's proxy, no extra config |
| Rate limiting / cache | In-process by default; set `REDIS_URL` to share state between instances |
| PDF export | ReportLab runs inside the API; the browser downloads via `Content-Disposition` |
| Secrets | Only environment variables — no `.env` file is deployed, and `.env*` is git-ignored |
| Uploads / disk | None. The app writes no user files, so no Render disk is needed |

---

## 5. Free-tier behaviour to expect

1. **Sleep on idle.** A free Render web service spins down after ~15 minutes without
   traffic; the next request waits ~30–60 s for the cold start. A research session that
   was running when the instance slept is marked resumable on boot and can be resumed
   from the UI. Upgrade the instance type to avoid both.
2. **Free PostgreSQL expires.** Render's free database is time-limited (30 days) and is
   deleted afterwards. Move to a paid plan before then, or you lose accounts and reports.
3. **One instance only.** The pipeline runs as in-process asyncio tasks, so keep the
   service at a single instance; horizontal scaling needs the Redis cache plus a queue.
4. **512 MB RAM.** The workflow holds source text and report drafts in memory; `MAX_AGENTS`,
   `MAX_ITERATIONS` and `MAX_FETCH_CHARS` are the levers if a large session is OOM-killed.

---

## 6. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Render build: `error: Microsoft Visual C++ …` / source build of `asyncpg` | Python version without wheels | Keep `PYTHON_VERSION=3.12.6` from `render.yaml` |
| Startup: `TypeError: connect() got an unexpected keyword argument 'sslmode'` | URL pasted before the normaliser existed | Redeploy on current `main`; the config strips `sslmode` itself |
| Startup: `invalid dsn: scheme is expected to be a valid URL scheme` | `DATABASE_URL` left as `postgres://…` on an old checkout | Same fix — or prefix it by hand with `postgresql+asyncpg://` |
| Startup: `password authentication failed` | Inside Render, the **external** URL was used while the database is internal-only (or a password was rotated) | Use the **Internal Database URL**; re-copy after any rotation |
| Browser: `blocked by CORS policy` | `CORS_ORIGINS` missing the exact frontend origin, or still on the localhost default | Update the variable on Render and let it restart |
| Frontend calls `localhost:8000` in production | `NEXT_PUBLIC_API_URL` missing or added after the build | Set it and redeploy on Vercel |
| Frontend: `Cannot reach the ResearchFlow API at …` | Service asleep or crashed | Wake `/health`; check Render logs |
| `/health` 200 but sign-up 500 | Tables missing | Confirm the start command includes `alembic upgrade head`; check Render logs for the migration output |
| Live status panel stays on "connecting" | SSE opened against `http://` from an `https://` page, or a proxy buffering the stream | Use the `https://` API URL; Render does not buffer SSE |
| Vercel build: `No Next.js version detected` | Root Directory not set | Set it to `frontend` |
| Vercel build: `command not found: bun` | Bun not used for the install | Set Install Command to `bun install --frozen-lockfile` |

Render logs (Dashboard → service → **Logs**) carry the traceback for anything the API
returns as a generic 500; the app logs the full exception server-side and returns a
sanitised message to the client.
