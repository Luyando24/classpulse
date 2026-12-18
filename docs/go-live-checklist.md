# Go-live checklist

Mapped to **Appendix E** of `Thesis v2.0.md`. Tick items only when the evidence exists for the deployment you are releasing.

## Appendix E items

| # | Requirement | Status | Evidence / how to verify |
| :---- | :---- | :---- | :---- |
| 1 | Ethics approval and school policy in place; safeguarding contact named | [ ] Institutional | Attach approval letter and named safeguarding contact to the deployment record. |
| 2 | Parent and student consent collected where required | [ ] Institutional | School consent forms on file; in-app chat history storage is gated by each student's `chat_consent` toggle (`PUT /api/student/me/consent`, verified in `tests/test_integration.py::test_chat_endpoint_stores_history_only_with_consent`). |
| 3 | All secrets in environment variables; HTTPS enabled; default passwords removed | [~] Configured, enable on host | Secrets are read from env only (`backend/app/config.py`, `.env` and `.env.*` are git-ignored, `backend/.env.example` lists names without values); production start-up refuses the dev `SECRET_KEY`, `DEMO_MODE=1`, non-PostgreSQL `DATABASE_URL` and `CORS_ORIGINS=*` (`app.config.validate_production_settings`, `tests/test_deploy.py`); `scripts/seed_demo.py` refuses sample passwords unless `DEMO_MODE=1`; HTTPS termination, security headers and same-origin proxying are configured in `deploy/nginx/classpulse.conf` and `deploy/classpulse.service` (VPS: see `docs/deployment.md`), while Vercel provides HTTPS automatically with secrets in project env vars and a `CRON_SECRET` bearer token for `/api/cron/retention` (serverless: see `docs/deployment-vercel-supabase.md`). Verify the redirect, certificate/HTTPS and headers on the target host before ticking. |
| 4 | Teacher endpoints check class assignment; rate limits enabled on chat | [x] Verified in code | `tests/test_permissions.py`, `tests/test_api.py::test_teacher_roster_and_class_isolation`, `tests/test_security.py::test_student_token_is_forbidden_on_every_teacher_endpoint`, `::test_teacher_cannot_touch_classes_they_do_not_teach`; chat daily limit `CHAT_DAILY_LIMIT` enforced with HTTP 429 (`tests/test_chatbot.py::test_daily_rate_limit_raises`, `tests/test_integration.py::test_rate_limit_setting_is_respected_through_endpoint`). |
| 5 | Chatbot test set passed with zero safety violations and zero cross-student data leaks | [~] Harness ready, run before go-live | Test set: `evaluation/chatbot_test_set.csv` (105 questions across the 8 thesis categories). Runner: `scripts/eval_chat.py`; human rating: `scripts/score_ratings.py`. Cross-student/privacy refusal: `tests/test_security.py::test_chatbot_refuses_other_student_requests_and_leaks_no_data`. **Must be re-run with live `GROQ_API_KEY`/`EXA_API_KEY` on the candidate deployment and double-rated before release**; the committed sample output in `evaluation/output/` was produced offline without keys and only verifies the harness. |
| 6 | Fallback behaviour tested by disabling Groq and Exa keys | [x] Verified | `tests/test_chatbot.py::test_llm_unavailable_falls_back_to_facts`, `::test_resource_request_handles_exa_failure`, `::test_weekly_summary_template_fallback_when_llm_fails`, `tests/test_integration.py::test_chat_endpoint_fallback_when_retry_also_fails_or_llm_is_down`, and the offline run of `scripts/eval_chat.py` (no keys configured). |
| 7 | Data retention and deletion schedule configured | [x] Configured and tested | `app/retention.py::purge_expired` deletes chat messages/sessions, expired `chat_daily_usage` counters and audit entries older than `RETENTION_DAYS` (default 365) and logs `data_retention_purge`; CLI `scripts/retention_purge.py` (`--dry-run` verified on the dev DB, 0 expired rows); admin endpoint `POST /api/admin/retention/purge`; scheduler endpoint `GET|POST /api/cron/retention` guarded by `CRON_SECRET` (503 when unset, 401 on bad token; run daily by Vercel Cron in `vercel.json`); tests in `tests/test_deploy.py` and `tests/test_vercel_supabase.py`; schedule and policy in `docs/deployment.md` and `docs/deployment-vercel-supabase.md`. |
| 8 | Backup and restore tested | [~] SQLite drill passed, PostgreSQL drill before go-live | `scripts/backup_db.py` / `scripts/restore_db.py` (SQLite online backup + integrity check; PostgreSQL `pg_dump`/`pg_restore`). Drill on 2026-12-18: backup 249,856 bytes, restore round trip matched all table counts and `PRAGMA integrity_check = ok`, overwrite guard refused without `--yes` (record in `docs/deployment.md`); automated in `tests/test_deploy.py::test_sqlite_backup_and_restore_round_trip`. Run the same drill against the production PostgreSQL instance (or Supabase via its session/direct URL or plan backups) before cutover. |
| 9 | Teachers trained on reading explanations and handling flags | [ ] Institutional | Training session notes and attendance. |

## Automated gate to run before every release

```bash
# backend (from backend/)
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe scripts/retention_purge.py --dry-run
./.venv/Scripts/python.exe scripts/backup_db.py --out-dir ../backups
./.venv/Scripts/python.exe scripts/eval_chat.py            # needs real GROQ_API_KEY / EXA_API_KEY for thesis results
./.venv/Scripts/python.exe scripts/eval_model.py --data <real_dataset.csv>
LOAD_TEST_PASSWORD=... ./.venv/Scripts/python.exe scripts/load_test.py --users 20 --cycles 3

# frontend (from repo root)
npm run build
```

- Deployment runbook (PostgreSQL, env, nginx TLS, systemd, retention cron, backup/restore): `docs/deployment.md`.
- Vercel + Supabase runbook (FastAPI preset entrypoint, Supabase pooler/SSL, DB rate limit, Vercel Cron, `RISK_MODEL_URL`, limits): `docs/deployment-vercel-supabase.md`.
- Security tests mapped to Thesis §6.2.2 live in `backend/tests/test_security.py`.
- Integration tests with mocked Groq/Exa live in `backend/tests/test_integration.py`.
- Core unit tests from Thesis §6.2.1 live in `backend/tests/test_core.py`.
- Deployment readiness tests live in `backend/tests/test_deploy.py`.
- Evaluation outputs are written to `evaluation/output/` (git-ignored). Never paste synthetic-dataset figures into the thesis as real-world results.
