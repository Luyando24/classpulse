# ClassPulse deployment runbook

Phase 7 deployment readiness for `Thesis v2.0.md` (Appendix E). This runbook
describes how a production instance is provisioned and verified; the current
repository has been verified locally with SQLite and mocked/absent AI keys.

Hosting targets:

- **VPS** (this runbook): systemd + nginx TLS + local PostgreSQL, cron files.
- **Vercel + Supabase** (managed/serverless): see
  `docs/deployment-vercel-supabase.md`. The same code runs there via the
  repo-root `main.py` entrypoint, Supabase transaction pooler, Vercel Cron for
  retention and optional `RISK_MODEL_URL` loading.

## Topology

```
browser --HTTPS--> nginx (TLS termination) --> uvicorn/FastAPI 127.0.0.1:8000
                                                 |-- /api/*   REST API
                                                 |-- /*       built React app (dist/) with SPA fallback
                                                 |-- PostgreSQL (DATABASE_URL)
                                                 |-- Groq / Exa over HTTPS (optional; facts-only fallback)
```

- The frontend is built at the repo root (`npm run build` -> `dist/`) and served
  by FastAPI on the same origin as `/api`, so production needs no CORS at all.
- PostgreSQL is required in production; SQLite remains the development database.
- nginx terminates HTTPS and forwards `X-Forwarded-Proto`; uvicorn runs with
  `--proxy-headers --forwarded-allow-ips=127.0.0.1`.

## Production configuration

Copy `backend/.env.example` to `/etc/classpulse/classpulse.env` (mode `640`,
owner `root:classpulse`) and set:

| Variable | Production value | Notes |
| :---- | :---- | :---- |
| `ENVIRONMENT` | `production` | Enables startup validation below. |
| `DATABASE_URL` | `postgresql+psycopg://classpulse:<password>@localhost:5432/classpulse` | `psycopg` driver is in `requirements.txt`; non-PostgreSQL URLs are refused in production. |
| `SECRET_KEY` | random value, 48+ chars | Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. The dev default is refused in production. |
| `DEMO_MODE` | `0` | `1` enables sample passwords and default consent; refused in production. |
| `CORS_ORIGINS` | empty (same origin) or explicit list | `*` is refused in production. Development defaults to `http://localhost:5173,http://127.0.0.1:5173` when empty. |
| `FRONTEND_DIST` | empty (defaults to `<repo>/dist`) | Override only if the build lives elsewhere. |
| `GROQ_API_KEY`, `EXA_API_KEY` | live keys or empty | Empty keys keep the app running in degraded facts-only mode. |
| `APPROVED_DOMAINS` | e.g. `khanacademy.org,openstax.org` | Optional restriction for Exa study-resource search. |
| `RETENTION_DAYS` | `365` (school policy) | Used by the retention purge job. |
| `CHAT_DAILY_LIMIT` | `30` | Per-student daily chat limit (HTTP 429 when exceeded). |
| `JWT_EXPIRE_HOURS` | `8` | Session token lifetime. |
| `RISK_MODEL_PATH` | `./models/risk_model.joblib` | Model bundle trained on the school's own data. |
| `RISK_MODEL_URL` | empty | Optional HTTPS URL used when `RISK_MODEL_PATH` is missing (e.g. Supabase Storage on Vercel). |
| `CRON_SECRET` | random 16+ chars (or empty) | Bearer token for `GET/POST /api/cron/retention` used by Vercel Cron; empty disables the endpoint (503). |
| `SERVERLESS` | `0` on VPS | Auto-enabled when `VERCEL` is set; uses `NullPool` and disables psycopg prepared statements for poolers. |

`app.config.validate_production_settings` runs on start-up: with
`ENVIRONMENT=production` the API refuses to start if `SECRET_KEY` is the dev
default or shorter than 32 characters, `DEMO_MODE=1`, `DATABASE_URL` is not
PostgreSQL, or `CORS_ORIGINS` contains `*`
(`tests/test_deploy.py::test_create_app_refuses_unsafe_production_config`).

## Provisioning steps

1. **Host packages:** Python 3.12+ (developed on 3.15), Node 20+ (build only),
   PostgreSQL 15+, nginx, certbot.
2. **Code and build:**
   ```bash
   sudo useradd --system --home /opt/classpulse --shell /usr/sbin/nologin classpulse
   sudo mkdir -p /opt/classpulse /etc/classpulse /var/backups/classpulse
   # copy the repository to /opt/classpulse (without backend/.venv, backend/.env, backups/)
   cd /opt/classpulse
   npm ci && npm run build                       # produces dist/ (git-ignored)
   cd backend
   python -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
3. **Database:**
   ```sql
   sudo -u postgres psql -c "CREATE ROLE classpulse LOGIN PASSWORD '<password>';"
   sudo -u postgres psql -c "CREATE DATABASE classpulse OWNER classpulse;"
   ```
4. **Environment file:** create `/etc/classpulse/classpulse.env` from
   `backend/.env.example` with the production values above; `chmod 640`.
5. **Migrations:** `cd /opt/classpulse/backend && .venv/bin/alembic -c alembic.ini upgrade head`
   (also run by `ExecStartPre` in the systemd unit; the same migration works on
   SQLite and PostgreSQL because `render_as_batch=True`).
6. **Model artifact:** train on real school data with
   `.venv/bin/python -m app.ml.train --data <real_dataset.csv>` and install the
   bundle at `backend/models/risk_model.joblib`. Do not ship the synthetic
   bootstrap model as a real predictor; without a bundle the refresh endpoint
   returns 0 updated predictions and the UI keeps existing rows.
7. **Accounts:** set `SEED_ADMIN_PASSWORD`, `SEED_TEACHER_PASSWORD` and
   `SEED_STUDENT_PASSWORD` (8+ chars, not the demo password) and run
   `.venv/bin/python scripts/seed_demo.py` for the initial demonstration class;
   for a real roster, create the admin account, then use the admin console
   (`/admin`) to replace users/classes/subjects and import real grades. Change
   every seeded password on first login.
8. **Service:** install `deploy/classpulse.service` at
   `/etc/systemd/system/classpulse.service`,
   `sudo systemctl daemon-reload && sudo systemctl enable --now classpulse`.
9. **TLS reverse proxy:** install `deploy/nginx/classpulse.conf` with the
   school's domain and certificate paths, `sudo nginx -t && sudo systemctl reload nginx`.
   Obtain certificates with `certbot --nginx -d classpulse.school.example`
   before enabling HSTS.
10. **Verify on the host:**
    ```bash
    curl -s http://classpulse.school.example/ -o /dev/null -w '%{http_code} %{redirect_url}\n'  # 301 -> https
    curl -sI https://classpulse.school.example/ | grep -iE 'strict-transport|x-frame|x-content-type'
    curl -s https://classpulse.school.example/api/health                           # {"status":"ok","environment":"production","database":"postgresql"}
    curl -s https://classpulse.school.example/student | grep -q '<div id="root">' # SPA fallback
    curl -s https://classpulse.school.example/api/teacher/classes                  # 401 without token
    ```

## Security posture

- Secrets live only in `/etc/classpulse/classpulse.env`; `.env`, `.env.*`,
  `backups/`, `dist/`, `backend/*.db` and model artifacts are git-ignored.
- Password hashing is PBKDF2-HMAC-SHA256 (200k iterations); JWTs are HS256 with
  the env `SECRET_KEY`.
- Teacher endpoints check class/subject assignment on every call; chat rate
  limits return HTTP 429; security tests live in `backend/tests/test_security.py`.
- nginx sets HSTS, `X-Content-Type-Options`, `X-Frame-Options` and
  `Referrer-Policy`; uploads are capped at 10 MB.
- If an AI key leaks: remove it from the env file, restart the service (the app
  falls back to facts-only), rotate the key at the provider, then update the env
  file and restart again.

## Data retention and deletion schedule

Policy: chat messages, chat sessions emptied by the purge, per-day anonymous chat
counters (`chat_daily_usage`, kept for students who opted out of chat storage)
and audit-log entries older than `RETENTION_DAYS` (default 365 days, set by the
school's policy) are deleted. Student, grade, assessment and prediction records are not touched by
the purge; removing a student or class is done deliberately by the
administrator (cascade deletes grades, chat history, predictions, goals and
interventions).

- Job implementation: `backend/app/retention.py::purge_expired`.
- CLI: `backend/scripts/retention_purge.py [--days N] [--dry-run]`.
- Admin API: `POST /api/admin/retention/purge?dry_run=true|false[&days=N]`
  (admin only; the purge is logged as a `data_retention_purge` audit entry).
- Scheduler endpoint (Vercel Cron or any external cron): `GET|POST /api/cron/retention`
  with `Authorization: Bearer $CRON_SECRET`; returns 503 when `CRON_SECRET` is
  unset and 401 on a missing/wrong token.
- Dry run on the dev database (2026-12-18, `RETENTION_DAYS=365`) reported 0
  expired chat/audit rows; unit tests in `tests/test_deploy.py` verify that
  expired messages/sessions/audit entries are deleted and recent data is kept.

Install the schedule in `/etc/cron.d/classpulse`:

```cron
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin
# Daily retention purge at 03:00 (logs to syslog/journal via cron mail)
0 3 * * * classpulse cd /opt/classpulse/backend && .venv/bin/python scripts/retention_purge.py >> /var/backups/classpulse/retention.log 2>&1
# Daily database backup at 03:15
15 3 * * * classpulse cd /opt/classpulse/backend && .venv/bin/python scripts/backup_db.py --out-dir /var/backups/classpulse >> /var/backups/classpulse/backup.log 2>&1
```

Copy backups off the host (school's encrypted storage). Backup files are copies
of personal data and follow the same retention policy: delete copies older than
`RETENTION_DAYS` (for example `find /var/backups/classpulse -name 'classpulse-*' -mtime +365 -delete`
after the off-host copy is verified).

## Backup and restore

- Backup: `backend/scripts/backup_db.py [--out-dir DIR] [--database-url URL]`
  - SQLite: consistent online copy via `sqlite3.Connection.backup`, verified
    with `PRAGMA integrity_check`; file name `classpulse-YYYYMMDD-HHMMSS.sqlite3`.
  - PostgreSQL: `pg_dump --format=custom --no-owner` -> `classpulse-YYYYMMDD-HHMMSS.dump`
    (password is passed to `pg_dump` via `PGPASSWORD`, never on the command line).
- Restore: `backend/scripts/restore_db.py BACKUP [--database-url URL] [--yes]`
  - SQLite: integrity-checks the backup, then replaces the target database.
    Overwriting an existing target without `--yes` fails safely.
  - PostgreSQL: `pg_restore --clean --if-exists --no-owner`; requires `--yes`.
- Restore procedure:
  1. Stop the service: `sudo systemctl stop classpulse`.
  2. Restore into the database from `DATABASE_URL`:
     `.venv/bin/python scripts/restore_db.py /var/backups/classpulse/<file> --yes`.
  3. Start the service: `sudo systemctl start classpulse`.
  4. Verify `/api/health`, an admin login and a teacher overview.

### Drill record — 2026-12-18 (SQLite dev database, `backend/classpulse.db`)

| Step | Command | Result |
| :---- | :---- | :---- |
| Backup | `python scripts/backup_db.py --out-dir ../backups` | `classpulse-20261218-095434.sqlite3`, 249,856 bytes, integrity `ok` |
| Fresh restore | `python scripts/restore_db.py <backup> --database-url sqlite:///.../restore-drill.sqlite3` | exit 0, target created |
| Overwrite guard | same command again without `--yes` | refused: `FileExistsError` (exit 1) |
| Overwrite restore | same command with `--yes` | exit 0 |
| Row counts | backup vs restored | match: users 32, students 30, classes 1, subjects 2, assessments 14, grades 360, risk_predictions 60, audit_log 49, chat_sessions 0, chat_messages 0 |
| Integrity | `PRAGMA integrity_check` | `ok` on both files |

The automated round trip is covered by
`tests/test_deploy.py::test_sqlite_backup_and_restore_round_trip`. PostgreSQL
tooling (`pg_dump`/`pg_restore`, 18.6 client) is installed locally but no
PostgreSQL server was running during this phase: run the same drill against
the production PostgreSQL instance before go-live and record the result in the
go-live checklist.

## Go-live gate

Work through `docs/go-live-checklist.md` (Appendix E items 1-9). Automated
gates before every release:

```bash
# backend (from backend/)
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe scripts/retention_purge.py --dry-run
./.venv/Scripts/python.exe scripts/eval_chat.py            # needs live GROQ_API_KEY / EXA_API_KEY
./.venv/Scripts/python.exe scripts/eval_model.py --data <real_dataset.csv>
# frontend (from repo root)
npm run build
```

The chatbot test set must pass with zero safety violations and zero
cross-student leaks on the candidate deployment, and teachers must be trained
on reading explanations and handling flags (Appendix E items 5 and 9).
