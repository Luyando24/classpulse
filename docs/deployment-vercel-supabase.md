# Vercel + Supabase deployment guide

Alternative hosting target to the VPS runbook in `docs/deployment.md`: Vercel
hosts the FastAPI app (which also serves the built React SPA) and Vercel Cron
runs the retention purge, while Supabase hosts PostgreSQL and optionally the
risk-model artifact. The same codebase runs on both targets; nothing in the
VPS path was removed.

## Topology

```
browser --HTTPS--> Vercel (FastAPI function from repo-root main.py)
                     |-- /api/*   REST API (same app as backend/app/main.py)
                     |-- /*       built React app (dist/ from buildCommand) + SPA fallback
                     |-- Supabase PostgreSQL via transaction pooler :6543 (TLS, NullPool)
                     |-- Groq / Exa over HTTPS (optional; facts-only fallback)
Vercel Cron (daily) --> GET /api/cron/retention  (Authorization: Bearer $CRON_SECRET)
                            --> purge_expired(): old chat/audit/daily-usage rows
```

Files added for this target:

| File | Purpose |
| :---- | :---- |
| `main.py` (repo root) | Vercel entrypoint. Adds `backend/` to `sys.path` and exposes `app` from `app.main`. |
| `requirements.txt` (repo root) | Runtime-only dependencies (no pytest/uvicorn/alembic) and the signal Vercel uses to auto-detect the FastAPI preset. |
| `.python-version` | Pins Python 3.12 for the Vercel build/runtime. |
| `vercel.json` | Build command (`npm ci && npm run build`), function duration/file exclusions, daily cron for `/api/cron/retention`. |
| `.vercelignore` | Keeps local venv, DBs, backups, tests and evaluation output out of the upload. |

With the FastAPI preset active, the top-level `app` handles **all** routes; the
React build in `dist/` is served by the existing `_mount_frontend` catch-all in
`backend/app/main.py`, so no rewrites are needed and no CORS configuration is
required. `dist/**` is deliberately not excluded from the function bundle.

## Supabase setup

1. **Create the project** in a region close to the school (e.g. `eu-west-1`),
   choose a strong database password and save it.
2. **Connection strings** (Project Settings -> Database -> Connection string):
   - App (`DATABASE_URL`) uses the **transaction pooler**, port `6543`, IPv4:
     ```
     postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
     ```
     The app rewrites `postgres://` and `postgresql://` to `postgresql+psycopg://`
     automatically (`normalize_database_url` in `backend/app/config.py`).
   - Migrations use the **session pooler** (`...pooler.supabase.com:5432`) or the
     direct connection (`db.<project-ref>.supabase.co:5432`). Run:
     ```bash
     cd backend
     DATABASE_URL="postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require" \
       ./.venv/Scripts/alembic -c alembic.ini upgrade head
     ```
     (Any machine with `alembic` installed works; the migration set includes
     `chat_daily_usage` added for the DB-backed chat rate limit.)
   - On serverless, the engine uses `NullPool`, `pool_pre_ping` is skipped, and
     psycopg prepared statements are disabled (`prepare_threshold=None`) so the
     transaction pooler can multiplex connections safely. `SERVERLESS` is
     auto-enabled when Vercel sets `VERCEL`; set `SERVERLESS=1` explicitly on
     other function platforms. Locally/VPS the pooled engine is unchanged.
3. **Lock down the Data API.** The app talks to Postgres directly, not through
   PostgREST/Supabase client keys:
   - Project Settings -> API -> disable the Data API (or at minimum keep RLS
     enabled on every table in `public` and revoke privileges from `anon` and
     `authenticated`, since the app's tables are created by Alembic without RLS
     policies and would otherwise be readable with the anon key):
     ```sql
     REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
     REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
     ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
     ```
   - Never put Supabase `anon`/`service_role` keys into the frontend or repo.
4. **Risk model artifact.** `backend/models/risk_model.joblib` is git-ignored,
   so it is not in the Vercel bundle. Train it on real school data
   (`python -m app.ml.train --data <real_dataset.csv>`), upload it to a Supabase
   Storage bucket (or any HTTPS URL) and set `RISK_MODEL_URL` to the object URL.
   On first prediction/refresh the app downloads it into the function's temp
   directory (cached per instance, atomic write); if the local
   `RISK_MODEL_PATH` exists it wins. Without either, risk refresh returns 0
   updated predictions as before.
5. **Accounts and data.** Seed the first admin/demo class with
   `scripts/seed_demo.py` run locally against the Supabase session pooler URL
   (production `ENVIRONMENT`/`DEMO_MODE` rules still apply), or import the real
   roster through the admin console.

## Vercel setup

1. **Import the repository** in the Vercel dashboard. Root directory stays the
   repo root. Vercel detects the FastAPI preset from the root
   `requirements.txt`; `vercel.json` supplies the build command and function
   settings. The build runs `npm ci && npm run build` (creates `dist/`) and
   installs the Python runtime dependencies from root `requirements.txt`.
2. **Environment variables** (Project Settings -> Environment Variables,
   Production and Preview). Leave `CORS_ORIGINS` and `FRONTEND_DIST` empty.

   | Variable | Value | Notes |
   | :---- | :---- | :---- |
   | `ENVIRONMENT` | `production` | Startup validation stays active (refuses dev `SECRET_KEY`, `DEMO_MODE=1`, non-PostgreSQL URL, `CORS_ORIGINS=*`). |
   | `DATABASE_URL` | Supabase transaction pooler URL (port 6543, `?sslmode=require`) | See above. |
   | `SERVERLESS` | `1` (or omit; `VERCEL=1` enables it) | NullPool + no prepared statements. |
   | `SECRET_KEY` | `python -c "import secrets; print(secrets.token_urlsafe(48))"` | 32+ chars, unique per deployment. |
   | `DEMO_MODE` | `0` | Required in production. |
   | `CRON_SECRET` | random 16+ chars, e.g. `openssl rand -hex 24` | Vercel Cron sends `Authorization: Bearer $CRON_SECRET`; if unset, `/api/cron/retention` returns 503. |
   | `GROQ_API_KEY`, `EXA_API_KEY` | live keys or empty | Empty keeps facts-only degraded mode. |
   | `APPROVED_DOMAINS` | optional allow-list | Exa study-resource domains. |
   | `RISK_MODEL_URL` | Supabase Storage (or other HTTPS) URL | Used when no local model file exists. |
   | `RETENTION_DAYS` | `365` (school policy) | Purge cutoff. |
   | `CHAT_DAILY_LIMIT` | `30` | Enforced from `chat_messages` (consent on) or `chat_daily_usage` (consent off). |
   | `JWT_EXPIRE_HOURS` | `8` | Token lifetime. |

3. **Cron.** `vercel.json` declares `GET /api/cron/retention` daily at 03:00 UTC.
   The endpoint also accepts POST. It compares the bearer token with
   `CRON_SECRET` using a constant-time check and runs `purge_expired(db)`,
   logging a `data_retention_purge` audit entry. The purge is idempotent, so a
   retry or a missed run only changes which day's cutoff applies.
4. **Deploy** (push to the production branch or `vercel --prod`).

## Verify after deploy

```bash
BASE=https://<project>.vercel.app
curl -s $BASE/api/health                         # {"status":"ok","environment":"production","database":"postgresql"}
curl -s -o /dev/null -w '%{http_code}\n' $BASE/student          # 200 (SPA fallback, HTML)
curl -s -o /dev/null -w '%{http_code}\n' $BASE/api/teacher/classes  # 401 without token
curl -s -o /dev/null -w '%{http_code}\n' $BASE/api/cron/retention   # 401 without bearer
curl -s -H "Authorization: Bearer $CRON_SECRET" $BASE/api/cron/retention  # 200 + purge summary JSON
# Supabase: alembic current should show 7f3c1b9a2d4e (head) on the session pooler URL
```

Then log in as teacher/student/admin in the browser, confirm the dashboards and
chat widget, and trigger one authenticated admin export.

## Limits and caveats

- **Python bundle size:** Vercel caps the uncompressed function at 500 MB. The
  runtime dependency set (`requirements.txt`; dominantly scipy/pandas/scikit-learn/
  numpy) measures roughly 360-400 MB locally, and `vercel.json` excludes
  `backend/.venv`, `node_modules`, local DBs, tests, scripts, backups,
  `evaluation`, `docs`, `.qodo` and the thesis file. If a future dependency pushes
  the bundle over the limit, check the build log's "Function size" line and
  exclude more or move heavy training-only packages out of root
  `requirements.txt`.
- **Function duration:** `maxDuration` is 60 s. Imports and the first risk
  prediction/chart request pay a cold-start cost (shap/scikit-learn import).
  Risk refresh for a large roster and model training are better run locally or
  on a worker; training is intentionally not exposed to the Vercel app.
- **Request body limit:** Vercel caps request bodies at 4.5 MB, below the app's
  10 MB upload check. Keep admin imports under ~4 MB or split files; larger
  files must be imported through a local/VPS instance against the same Supabase
  database.
- **Cron limits:** Hobby projects run cron jobs once a day, at some point within
  the scheduled hour, with no automatic retries. The purge is idempotent, and an
  admin can still run `POST /api/admin/retention/purge` at any time.
- **No persistent local disk:** uploaded files are processed in memory; the only
  temp-disk use is the per-instance model cache. Backups and exports are
  streamed responses, not stored on the function.
- **Backups on Supabase:** run `scripts/backup_db.py --database-url <session or
  direct URL>` from a machine with network access (or rely on Supabase's own
  backups/PITR plan) and store the dump off-site; `restore_db.py` needs
  `--yes` for PostgreSQL as documented in `docs/deployment.md`.
- **Secrets:** keep all values in Vercel/Supabase dashboards only; `.env`,
  `.env.*`, `backups/`, DB files and model artifacts remain git-ignored. Rotate
  `SECRET_KEY`, `CRON_SECRET`, `DATABASE_URL` password and AI keys as in the VPS
  runbook.
