"""Deployment readiness tests: production config, CORS, SPA serving, retention, backup/restore."""

import sqlite3
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import make_token
from app.backup import backup_database, restore_database, sqlite_integrity_check
from app.config import DEV_SECRET_KEY, settings, validate_production_settings
from app.db import AuditLog, ChatMessage, ChatSession, User
from app.main import create_app
from app.retention import purge_expired


def auth(user):
    return {"Authorization": f"Bearer {make_token(user)}"}


def valid_production():
    return replace(
        settings,
        ENVIRONMENT="production",
        SECRET_KEY="k" * 48,
        DATABASE_URL="postgresql+psycopg://classpulse:pw@db.internal:5432/classpulse",
        DEMO_MODE=False,
        CORS_ORIGINS=(),
    )


# ---------- production configuration ----------


def test_production_validation_flags_unsafe_defaults():
    assert validate_production_settings(settings) == []  # development may use defaults

    bad = replace(
        settings,
        ENVIRONMENT="production",
        SECRET_KEY=DEV_SECRET_KEY,
        DEMO_MODE=True,
        DATABASE_URL="sqlite:///./classpulse.db",
        CORS_ORIGINS=("*",),
    )
    problems = validate_production_settings(bad)
    assert any("SECRET_KEY" in p for p in problems)
    assert any("DEMO_MODE" in p for p in problems)
    assert any("DATABASE_URL" in p for p in problems)
    assert any("CORS_ORIGINS" in p for p in problems)


def test_production_validation_rejects_short_secret_but_accepts_explicit_config():
    short = replace(valid_production(), SECRET_KEY="too-short")
    assert any("SECRET_KEY" in p for p in validate_production_settings(short))
    assert validate_production_settings(valid_production()) == []


def test_create_app_refuses_unsafe_production_config():
    unsafe = replace(
        settings,
        ENVIRONMENT="production",
        SECRET_KEY=DEV_SECRET_KEY,
        DEMO_MODE=False,
        DATABASE_URL="sqlite:///./classpulse.db",
        CORS_ORIGINS=(),
    )
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(unsafe)
    assert create_app(valid_production()).title.startswith("ClassPulse")


def test_postgres_driver_is_installed():
    from sqlalchemy import create_engine

    engine = create_engine("postgresql+psycopg://user:pw@localhost:5432/classpulse")
    assert engine.dialect.name == "postgresql"
    engine.dispose()


# ---------- CORS ----------


def test_cors_defaults_to_dev_origins_only_in_development():
    dev_app = create_app(replace(settings, CORS_ORIGINS=()))
    with TestClient(dev_app) as c:
        res = c.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"

    prod_app = create_app(replace(valid_production(), CORS_ORIGINS=()))
    with TestClient(prod_app) as c:
        res = c.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert "access-control-allow-origin" not in res.headers


def test_cors_production_allows_only_configured_origins():
    prod_app = create_app(replace(valid_production(), CORS_ORIGINS=("https://classpulse.school.example",)))
    with TestClient(prod_app) as c:
        good = c.get("/api/health", headers={"Origin": "https://classpulse.school.example"})
        evil = c.get("/api/health", headers={"Origin": "https://evil.example"})
    assert good.headers.get("access-control-allow-origin") == "https://classpulse.school.example"
    assert "access-control-allow-origin" not in evil.headers


# ---------- same-origin SPA serving ----------


@pytest.fixture
def dist_dir(tmp_path):
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "photos").mkdir()
    (d / "index.html").write_text("<!doctype html><div id=root>ClassPulse SPA</div>", encoding="utf-8")
    (d / "assets" / "app-123.js").write_text("console.log('ok')", encoding="utf-8")
    (d / "photos" / "mark.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP SECRET", encoding="utf-8")
    return d


def test_built_frontend_is_served_same_origin_with_spa_fallback(dist_dir):
    app = create_app(replace(settings, FRONTEND_DIST=str(dist_dir)))
    with TestClient(app) as c:
        root = c.get("/")
        assert root.status_code == 200 and "ClassPulse SPA" in root.text
        assert "ClassPulse SPA" in c.get("/student").text
        assert "ClassPulse SPA" in c.get("/admin/users").text
        assert "ClassPulse SPA" in c.get("/login").text

        js = c.get("/assets/app-123.js")
        assert js.status_code == 200 and "console.log('ok')" in js.text
        svg = c.get("/photos/mark.svg")
        assert svg.status_code == 200 and "<svg/>" in svg.text

        health = c.get("/api/health")
        assert health.status_code == 200 and health.json() == {"status": "ok"}
        missing = c.get("/api/does-not-exist")
        assert missing.status_code == 404 and missing.json()["detail"] == "Not found"

        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/photos/../../secret.txt"):
            res = c.get(path)
            assert "TOP SECRET" not in res.text


def test_app_without_built_frontend_has_no_spa_fallback(tmp_path):
    app = create_app(replace(settings, FRONTEND_DIST=str(tmp_path / "missing")))
    with TestClient(app) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/student").status_code == 404


# ---------- retention purge ----------


def _seed_chat_and_audit(db, school):
    student = school["amina"]
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=400)

    old_session = ChatSession(student_id=student.id, created_at=old)
    db.add(old_session)
    db.flush()
    db.add(ChatMessage(session_id=old_session.id, role="user", content="old question", created_at=old))

    mixed_session = ChatSession(student_id=student.id, created_at=old)
    db.add(mixed_session)
    db.flush()
    db.add_all(
        [
            ChatMessage(session_id=mixed_session.id, role="user", content="old message", created_at=old),
            ChatMessage(session_id=mixed_session.id, role="assistant", content="recent message", created_at=now),
        ]
    )

    recent_session = ChatSession(student_id=student.id, created_at=now)
    db.add(recent_session)
    db.flush()
    db.add(ChatMessage(session_id=recent_session.id, role="user", content="fresh", created_at=now))

    db.add(AuditLog(action="login", entity="user", details={}, created_at=old))
    db.add(AuditLog(action="login", entity="user", details={}, created_at=now))
    db.commit()
    return now


def test_retention_purge_dry_run_then_deletes_only_expired(db, school):
    now = _seed_chat_and_audit(db, school)
    before_messages = db.query(ChatMessage).count()
    before_sessions = db.query(ChatSession).count()

    preview = purge_expired(db, days=365, now=now, dry_run=True)
    assert preview["dry_run"] is True
    assert preview["chat_messages"] == 2
    assert preview["chat_sessions"] == 1
    assert preview["audit_log"] == 1
    assert db.query(ChatMessage).count() == before_messages
    assert db.query(ChatSession).count() == before_sessions
    assert db.query(AuditLog).filter_by(action="data_retention_purge").count() == 0

    result = purge_expired(db, days=365, now=now)
    assert result["dry_run"] is False
    assert result["chat_messages"] == 2
    assert result["chat_sessions"] == 1
    assert result["audit_log"] == 1

    contents = {m.content for m in db.query(ChatMessage).all()}
    assert contents == {"recent message", "fresh"}
    session_ids = {s.id for s in db.query(ChatSession).all()}
    assert len(session_ids) == 2  # the emptied old session is gone; mixed and recent remain
    audit_actions = sorted(a.action for a in db.query(AuditLog).all())
    assert audit_actions == ["data_retention_purge", "login"]
    purge_entry = db.query(AuditLog).filter_by(action="data_retention_purge").one()
    assert purge_entry.details["chat_messages"] == 2


def test_retention_requires_non_negative_days(db):
    with pytest.raises(ValueError):
        purge_expired(db, days=-1)


def test_admin_retention_endpoint_is_admin_only(client, db, school):
    headers = auth(school["amina"].user)
    assert client.post("/api/admin/retention/purge?dry_run=true", headers=headers).status_code == 403
    assert client.post("/api/admin/retention/purge", headers=auth(school["teacher"])).status_code == 403
    assert client.post("/api/admin/retention/purge").status_code == 401

    admin = User(email="admin@example.com", password_hash="x", role="admin", display_name="Admin")
    db.add(admin)
    db.commit()

    preview = client.post("/api/admin/retention/purge?dry_run=true", headers=auth(admin))
    assert preview.status_code == 200
    assert preview.json()["dry_run"] is True
    assert preview.json()["days"] == settings.RETENTION_DAYS

    ran = client.post("/api/admin/retention/purge?days=0&dry_run=false", headers=auth(admin))
    assert ran.status_code == 200
    assert ran.json()["dry_run"] is False
    entry = db.query(AuditLog).filter_by(action="data_retention_purge").one()
    assert entry.actor_id == admin.id

    bad = client.post("/api/admin/retention/purge?days=-5", headers=auth(admin))
    assert bad.status_code == 422


# ---------- backup and restore ----------


def _make_sqlite_db(path):
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    con.executemany("INSERT INTO items (name) VALUES (?)", [("one",), ("two",)])
    con.commit()
    con.close()
    return f"sqlite:///{path.as_posix()}"


def _item_names(path):
    con = sqlite3.connect(str(path))
    try:
        return [row[0] for row in con.execute("SELECT name FROM items ORDER BY id")]
    finally:
        con.close()


def test_sqlite_backup_and_restore_round_trip(tmp_path):
    source = tmp_path / "source.db"
    url = _make_sqlite_db(source)

    backup = backup_database(tmp_path / "backups", database_url=url)
    assert backup.suffix == ".sqlite3" and backup.is_file()
    assert sqlite_integrity_check(backup) == "ok"
    assert _item_names(backup) == ["one", "two"]

    con = sqlite3.connect(str(source))
    con.execute("INSERT INTO items (name) VALUES ('three')")
    con.commit()
    con.close()
    assert _item_names(source) == ["one", "two", "three"]

    restored = tmp_path / "restored.db"
    result = restore_database(backup, database_url=f"sqlite:///{restored.as_posix()}")
    assert result["backend"] == "sqlite"
    assert _item_names(restored) == ["one", "two"]

    with pytest.raises(FileExistsError):
        restore_database(backup, database_url=url)
    restore_database(backup, database_url=url, overwrite=True)
    assert _item_names(source) == ["one", "two"]
    assert sqlite_integrity_check(source) == "ok"


def test_backup_rejects_missing_database(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_database(tmp_path / "backups", database_url=f"sqlite:///{(tmp_path / 'missing.db').as_posix()}")
