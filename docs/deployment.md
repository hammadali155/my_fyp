# Jawhar Deployment Guide

Free-tier deployment of the Jawhar backend (FastAPI) on **Render** with a **Supabase** PostgreSQL database. Total cost: **$0**.

## Architecture

```
┌─────────────┐      HTTPS      ┌──────────────┐      HTTPS      ┌─────────────┐
│  Frontend   │ ───────────────►│  Render      │ ───────────────►│  Supabase   │
│  (KMP app)  │                 │  FastAPI     │                 │  PostgreSQL │
└─────────────┘                 └──────────────┘                 └─────────────┘
                                                    ▲
                                                    │ DATABASE_URL
                                            (set in Render env)
```

- **Render**: hosts the FastAPI backend (free tier, spins down after 15 min inactivity — kept alive via GitHub Actions cron).
- **Supabase**: hosts PostgreSQL (free tier, 500 MB DB, persistent across redeploys).
- **Frontend**: Android APK built locally; optional web target on GitHub Pages/Netlify.

## Prerequisites

1. GitHub account with this repo pushed.
2. Render account (free) — [render.com](https://render.com).
3. Supabase account (free) — [supabase.com](https://supabase.com).

## Step 1: Create the Supabase database

1. Log in to Supabase, create a new project (free tier).
2. Open **Connect** (or **Settings → Database**) and copy the **Session Pooler** URI. It looks like:
   ```
   postgresql://postgres.xxx:password@aws-0-xxx.pooler.supabase.com:5432/postgres
   ```
   The session pooler is IPv4-compatible and supports the prepared statements asyncpg uses. If you choose the transaction pooler (port `6543`), append `&prepared_statement_cache_size=0`.
3. Convert it for SQLAlchemy's asyncpg driver — replace the scheme with `postgresql+asyncpg://` and append `?ssl=require`:
   ```
   postgresql+asyncpg://postgres.xxx:password@aws-0-xxx.pooler.supabase.com:5432/postgres?ssl=require
   ```
   Use `ssl=require`, not `sslmode=require`: `sslmode` is a libpq parameter and asyncpg rejects it. The backend also normalizes `sslmode` to `ssl`, but the explicit form is clearer.
4. Save this — you'll paste it into Render as `DATABASE_URL`.

## Step 2: Configure the Render web service

1. Log in to Render and open the existing **`fyp-obss`** service (or create a new **Web Service** and connect the GitHub repo it tracks).
2. Confirm the service tracks the branch containing the latest `master` and that **Root Directory** is `backend`.
3. Set the build and start commands in **Settings**. `render.yaml` is a reference for a fresh Blueprint; it is not automatically applied to the existing service.

| Setting | Value |
|---------|-------|
| **Runtime** | Python |
| **Build command** | `pip install uv && uv sync --frozen --no-cache --no-dev --extra postgres --extra llm && uv run --no-sync alembic upgrade head` |
| **Start command** | `uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **Root directory** | `backend` |
| **Plan** | Free |
| **Region** | Oregon (or closest to you) |
| **Health check path** | `/health/live` |
| **Auto-deploy** | Yes (on push to your branch) |

The `--extra postgres` install is required: without it Alembic fails with `ModuleNotFoundError: No module named 'asyncpg'`. `--extra llm` installs `google-genai`; without it the Tutor returns 503 even when `GEMINI_API_KEY` is set. `uv run --no-sync` prevents the start command from re-syncing the environment without those extras.

4. Add these **Environment Variables**:

| Key | Value | Required? |
|-----|-------|-----------|
| `DATABASE_URL` | Your Supabase connection string from Step 1 (`...?ssl=require`) | Yes |
| `JWT_SECRET` | Any strong random string (Render can generate one) | Yes |
| `PYTHON_VERSION` | `3.11.18` (the project requires Python 3.11 or 3.12) | Yes |
| `CORS_ORIGINS` | `["*"]` (or your frontend domain) | No |
| `DEBUG` | `false` (also disables SQL echo) | No |
| `LOG_LEVEL` | `INFO` | No |
| `GEMINI_API_KEY` | Only if using the AI tutor; leave empty to disable | No |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | No |

5. Click **Save** and **Manual Deploy → Deploy latest commit**. Render will:
   - Clone the repo
   - Run the build command (installs deps with `uv`, runs Alembic migrations against Supabase)
   - Start the uvicorn server on `$PORT`

## Step 3: Verify the backend is live

Once the build succeeds, open:
```
https://fyp-obss.onrender.com/health/live
```
You should see `{"status":"alive"}`.

Also check:
```
https://fyp-obss.onrender.com/health/ready   (database ping)
https://fyp-obss.onrender.com/docs            (interactive API docs)
```

To confirm the current revision is live, `/api/v1/nahw/parsers` and `/api/v1/quran/juz` should return 200 instead of 404.

## Step 4: Seed the Quran corpus (one time)

Render cannot seed the corpus because `data/` is gitignored. Run this from your machine after the first successful deploy:

```bash
cd backend
export DATABASE_URL='postgresql+asyncpg://...:5432/postgres?ssl=require'
uv sync --frozen --extra postgres
uv run --no-sync alembic upgrade head
uv run --no-sync python ../scripts/ingest_quran.py
uv run --no-sync python ../scripts/seed_lessons.py
```

This requires the local `data/corpus/` directory (about 59 MB). The scripts are idempotent, so reruns are safe. Expected counts: 114 surahs, 6,236 verses, 77,429 words, 77,429 nahw annotations and 300 lessons.

`scripts/seed_demo.py` and `scripts/create_admin.py` refuse remote databases by design, so they cannot be run against Supabase. Create a normal account through the app; the starter deck provisions automatically.

## Step 5: Keep the backend awake (Render free tier)

Render free web services spin down after 15 minutes of inactivity. The checked-in workflow `.github/workflows/keep-alive.yml` pings `/health/live` every 10 minutes.

1. Go to your GitHub repo **Settings → Secrets and variables → Actions**.
2. Add a repository secret:
   - Name: `RENDER_BACKEND_URL`
   - Value: `https://fyp-obss.onrender.com` (your actual Render URL)
3. The workflow runs on schedule `*/10 * * * *` and can also be triggered manually from the Actions tab.

## Step 6: Connect the frontend

The KMP client probes the local backend first and falls back to the URL in `shared/composeResources/files/backend.env`:

```
BACKEND_URL=https://fyp-obss.onrender.com
```

If your Render URL changes, update that line and rebuild. The file ships inside the app, so never put secrets in it. Keep `defaultApiBaseUrl()` pointing at localhost so local development still works.

Rebuild the desktop app:
```bash
./kotlin run -m desktopApp
```

For Android, build the APK locally and install it on your device — it uses the same fallback URL.

## Step 7: Local development (optional)

If you want to run the backend locally before deploying:

```bash
cd backend
cp .env.example .env
# Edit .env if you want to use Supabase instead of SQLite
uv sync --extra postgres --extra llm
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

`--extra llm` is needed for the Tutor; `--extra postgres` is needed only when `DATABASE_URL` points at Supabase.

Then verify:
```bash
curl http://localhost:8000/health/live
```

## Repository structure for deployment

```
.
├── render.yaml                  # Render service definition (rootDir: backend)
├── .github/
│   └── workflows/
│       └── keep-alive.yml       # Pings /health/live every 10 min
├── backend/
│   ├── Dockerfile               # Multi-stage Docker build (alternative platforms)
│   ├── .env.example             # Template for local .env (gitignored)
│   ├── .env                     # Local secrets — NOT committed
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── app/                     # FastAPI application
│   └── alembic/                 # DB migrations
├── shared/                      # Kotlin Multiplatform module
│   └── src/data/api/
│       └── BackendConfig.kt     # reads composeResources/files/backend.env
└── AGENTS.md                    # Project context (deployment section updated)
```

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Build fails: `No pyproject.toml found` | Ensure `render.yaml` has `rootDir: backend` |
| Build fails: `No module named 'asyncpg'` | Add `--extra postgres` to the Render build command |
| Build fails: `cannot drop constraint srs_cards_pkey` | Use the dialect-aware `af458d94019b` migration (PostgreSQL branch) |
| App crashes on startup | Check `DATABASE_URL` is set in Render env vars |
| `TypeError: connect() got an unexpected keyword argument 'sslmode'` | Use `?ssl=require` in `DATABASE_URL` (or deploy the URL normalization) |
| `/health/ready` returns 503 | Supabase connection string may be wrong or SSL missing |
| Quran tabs are empty | Run the Step 4 corpus seed against Supabase |
| Tutor returns 503 | Build with `--extra llm` and set `GEMINI_API_KEY` |
| Backend spins down after inactivity | Expected on Render free — the keep-alive workflow handles it |
| Frontend can't connect | Update `BACKEND_URL` in `shared/composeResources/files/backend.env` |
| `JWT_SECRET` missing | Render can auto-generate one; set it manually in env vars |

## Known limitations

- Machine Nahw parsing (`/nahw/parse` for arbitrary text) needs the CamelParser sidecar on `localhost:8765`; it is not deployed with the backend. Corpus-first analysis (`/nahw/verse/...`) works.
- `seed_demo.py` and `create_admin.py` refuse remote databases by design.

## Why not sub-repos?

Keeping backend + frontend in one monorepo is the right call for a 2-person FYP:

- **Shared `shared/` module** is used by both frontend and backend tests — splitting repos means duplicating or version-pinning it.
- **Atomic changes**: one PR can touch a new backend endpoint and its frontend wiring together.
- **One CI config** instead of N.

The only downside is Render rebuilding the backend on frontend-only pushes. That's a ~1–2 minute free rebuild — harmless. If it bothers you, set `autoDeploy: false` in `render.yaml` and trigger backend deploys manually.

## Future platforms

The `backend/Dockerfile` is kept so you can move to Railway, Koyeb, Oracle Cloud, or Google Cloud later without rewriting build instructions. Render free tier uses native Python (not Docker), so `render.yaml` is the active config for now.
