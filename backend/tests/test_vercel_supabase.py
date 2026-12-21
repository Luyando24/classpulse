"""Vercel + Supabase adaptation: URL normalization, serverless engine, DB rate limit, cron, model URL, config files."""

import http.server
import importlib.util
import json
import threading
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool, QueuePool

from app.config import normalize_database_url, settings
from app.db import AuditLog, ChatDailyUsage, build_engine, engine_options, utcnow
from app.llm import chatbot
from app.ml import predict
from app.retention import purge_expired

REPO_DIR = Path(__file__).resolve().parents[2]
PG_URL = (
    "postgresql+psycopg://postgres.abc:pw@aws-0-eu-west-1.pooler.supabase.com:6543"
    "/postgres?sslmode=require"
)


def test_plain_postgres_urls_are_rewritten_to_psycopg():
    suffix = "postgres.abc:pw@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?sslmode=require"
    assert normalize_database_url(f"postgresql://{suffix}") == f"postgresql+psycopg://{suffix}"
    assert normalize_database_url(f"postgres://{suffix}") == f"postgresql+psycopg://{suffix}"
    assert normalize_database_url("postgresql+psycopg2://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    already = f"postgresql+psycopg://{suffix}"
    assert normalize_database_url(already) == already
    assert normalize_database_url("sqlite:///./classpulse.db") == "sqlite:///./classpulse.db"


def test_serverless_postgres_engine_uses_nullpool_and_disables_prepared_statements():
    opts = engine_options(PG_URL, serverless=True)
    assert opts["poolclass"] is NullPool
    assert opts["connect_args"] == {"prepare_threshold": None}
    engine = build_engine(PG_URL, serverless=True)
    assert isinstance(engine.pool, NullPool)
    engine.dispose()

    local_opts = engine_options(PG_URL, serverless=False)
    assert "poolclass" not in local_opts
    assert local_opts["pool_pre_ping"] is True
    assert local_opts["connect_args"] == {}
    local = build_engine(PG_URL, serverless=False)
    assert isinstance(local.pool, QueuePool)
    local.dispose()

    assert engine_options("sqlite:///./x.db", serverless=True) == {
        "connect_args": {"check_same_thread": False}
    }


def test_anonymous_chat_counter_persists_in_database(db, school):
    chanda = school["chanda"]
    amina = school["amina"]
    assert chanda.chat_consent is False
    assert chatbot.messages_used_today(db, chanda) == 0

    chatbot._bump_anonymous_count(db, chanda)
    chatbot._bump_anonymous_count(db, chanda)
    assert chatbot.messages_used_today(db, chanda) == 2
    assert chatbot.messages_used_today(db, amina) == 0

    rows = db.query(ChatDailyUsage).filter_by(student_id=chanda.id).all()
    assert len(rows) == 1 and rows[0].count == 2 and rows[0].day == date.today()

    rows[0].day = date.today() - timedelta(days=1)
    db.commit()
    assert chatbot.messages_used_today(db, chanda) == 0

    amina.chat_consent = True
    db.commit()
    chatbot._bump_anonymous_count(db, amina)
    assert db.query(ChatDailyUsage).filter_by(student_id=amina.id).count() == 0


def test_retention_purge_removes_expired_daily_usage(db, school):
    student = school["amina"]
    now = utcnow()
    old_day = (now - timedelta(days=400)).date()
    today = now.date()
    db.add_all(
        [
            ChatDailyUsage(student_id=student.id, day=old_day, count=5),
            ChatDailyUsage(student_id=student.id, day=today, count=1),
        ]
    )
    db.commit()

    preview = purge_expired(db, days=365, now=now, dry_run=True)
    assert preview["chat_daily_usage"] == 1
    assert db.query(ChatDailyUsage).count() == 2

    result = purge_expired(db, days=365, now=now)
    assert result["chat_daily_usage"] == 1
    remaining = db.query(ChatDailyUsage).all()
    assert [(row.day, row.count) for row in remaining] == [(today, 1)]


def test_cron_retention_requires_configured_secret(client, db, school, monkeypatch):
    from app.routers import cron as cron_router

    monkeypatch.setattr(cron_router, "settings", replace(settings, CRON_SECRET=""))
    assert client.get("/api/cron/retention").status_code == 503

    monkeypatch.setattr(cron_router, "settings", replace(settings, CRON_SECRET="test-cron-secret-123456"))
    assert client.get("/api/cron/retention").status_code == 401
    assert client.get("/api/cron/retention", headers={"Authorization": "Bearer wrong"}).status_code == 401

    ok = client.get(
        "/api/cron/retention",
        headers={"Authorization": "Bearer test-cron-secret-123456"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["dry_run"] is False and body["days"] == settings.RETENTION_DAYS
    db.expire_all()
    entry = db.query(AuditLog).filter_by(action="data_retention_purge").one()
    assert entry.actor_id is None


def test_root_main_entrypoint_exposes_fastapi_app():
    spec = importlib.util.spec_from_file_location("classpulse_vercel_entry", REPO_DIR / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with TestClient(module.app) as c:
        res = c.get("/api/health")
    assert res.status_code == 200 and res.json() == {"status": "ok"}


def test_vercel_config_and_entrypoint_files_are_consistent():
    config = json.loads((REPO_DIR / "vercel.json").read_text(encoding="utf-8"))
    assert config["buildCommand"] == "npm ci && npm run build"
    fn = config["functions"]["main.py"]
    assert fn["maxDuration"] >= 60
    excluded = fn["excludeFiles"]
    assert len(excluded) <= 256
    for needle in ("backend/.venv/**", "node_modules/**", "backend/*.db", "backups/**"):
        assert needle in excluded
    assert "dist/**" not in excluded
    assert config["crons"] == [{"path": "/api/cron/retention", "schedule": "0 3 * * *"}]

    reqs = (REPO_DIR / "requirements.txt").read_text(encoding="utf-8")
    assert "fastapi" in reqs and "psycopg" in reqs and "pytest" not in reqs
    assert (REPO_DIR / ".python-version").read_text(encoding="utf-8").strip() == "3.12"

    from app.main import app

    with TestClient(app) as c:
        res = c.get("/api/cron/retention")
    assert res.status_code in (401, 503)


@pytest.fixture
def model_server():
    state = {"payload": b"model-bytes", "hits": 0, "status": 200}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            state["hits"] += 1
            if state["status"] != 200:
                self.send_response(state["status"])
                self.end_headers()
                return
            body = state["payload"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state["url"] = f"http://127.0.0.1:{server.server_port}/risk_model.joblib"
    yield state
    server.shutdown()
    server.server_close()


def test_risk_model_is_downloaded_from_url_when_local_artifact_is_absent(model_server, monkeypatch, tmp_path):
    monkeypatch.setattr(
        predict,
        "settings",
        replace(settings, RISK_MODEL_PATH=str(tmp_path / "missing.joblib"), RISK_MODEL_URL=model_server["url"]),
    )
    monkeypatch.setattr(predict, "_model_cache_dir", lambda: tmp_path / "cache")
    predict.clear_cache()
    try:
        path = predict.resolve_model_path()
        assert path.read_bytes() == b"model-bytes"
        assert model_server["hits"] == 1

        assert predict.resolve_model_path() == path
        assert model_server["hits"] == 1

        existing = tmp_path / "local.joblib"
        existing.write_bytes(b"local")
        monkeypatch.setattr(
            predict,
            "settings",
            replace(settings, RISK_MODEL_PATH=str(existing), RISK_MODEL_URL="http://127.0.0.1:1/never"),
        )
        assert predict.resolve_model_path() == existing
    finally:
        predict.clear_cache()


def test_risk_model_download_failure_raises_file_not_found(model_server, monkeypatch, tmp_path):
    model_server["status"] = 500
    monkeypatch.setattr(
        predict,
        "settings",
        replace(settings, RISK_MODEL_PATH=str(tmp_path / "missing.joblib"), RISK_MODEL_URL=model_server["url"]),
    )
    monkeypatch.setattr(predict, "_model_cache_dir", lambda: tmp_path / "cache")
    with pytest.raises(FileNotFoundError, match="RISK_MODEL_URL"):
        predict.resolve_model_path()
    assert not list((tmp_path / "cache").glob("*.joblib"))
    assert not list((tmp_path / "cache").glob("*.part"))
