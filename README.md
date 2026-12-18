# ClassPulse

AI-powered student performance analysis and tracking system (thesis project, `Thesis v2.0.md`).

- **Backend:** FastAPI + SQLAlchemy in `backend/` (SQLite in development, PostgreSQL in production).
- **Frontend:** React + Vite + Tailwind at the repo root; built to `dist/` and served by the backend on the same origin.
- **Docs:** [`docs/deployment.md`](docs/deployment.md) (VPS runbook: env, PostgreSQL, nginx TLS, systemd, retention, backup/restore), [`docs/deployment-vercel-supabase.md`](docs/deployment-vercel-supabase.md) (Vercel + Supabase serverless runbook) and [`docs/go-live-checklist.md`](docs/go-live-checklist.md) (Appendix E gate).

## Local development

```bash
# backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python scripts/seed_demo.py          # demo only: DEMO_MODE=1 in backend/.env
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# frontend (repo root, separate terminal)
npm install
npm run dev                                         # http://localhost:5173, proxies /api to :8000
```

Tests: `cd backend && ./.venv/Scripts/python.exe -m pytest -q`.

Evaluation scripts live in `backend/scripts/` (`eval_model.py`, `eval_chat.py`, `score_ratings.py`, `load_test.py`); the chatbot test set is `evaluation/chatbot_test_set.csv`.
