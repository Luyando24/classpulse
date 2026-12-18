import os
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

from app.config import settings


def _sqlite_path(database_url: str) -> Path:
    parsed = make_url(database_url)
    if parsed.get_backend_name() != "sqlite":
        raise ValueError(f"Expected a SQLite URL, got {parsed.get_backend_name()}")
    if not parsed.database or parsed.database == ":memory:":
        raise ValueError("SQLite database URL has no file path")
    return Path(parsed.database).expanduser().resolve()


def _postgres_conn(database_url: str) -> tuple[str, dict]:
    parsed = make_url(database_url)
    if parsed.get_backend_name() not in ("postgresql", "postgres"):
        raise ValueError(f"Expected a PostgreSQL URL, got {parsed.get_backend_name()}")
    env: dict[str, str] = {}
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    conn = parsed.set(drivername="postgresql", password=None).render_as_string(hide_password=False)
    return conn, env


def _describe_target(database_url: str) -> str:
    parsed = make_url(database_url)
    backend = parsed.get_backend_name()
    if backend == "sqlite":
        return str(_sqlite_path(database_url))
    port = parsed.port or 5432
    return f"{parsed.host or 'localhost'}:{port}/{parsed.database}"


def _run_pg_tool(cmd: list[str], extra_env: dict) -> None:
    try:
        subprocess.run(cmd, check=True, env={**os.environ, **extra_env}, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError(f"{cmd[0]} was not found on PATH") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{cmd[0]} failed: {(exc.stderr or '').strip()[:400]}") from exc


def sqlite_integrity_check(path: str | Path) -> str:
    con = sqlite3.connect(str(path))
    try:
        row = con.execute("PRAGMA integrity_check").fetchone()
        return str(row[0]) if row else "unknown"
    finally:
        con.close()


def backup_database(
    dest_dir: str | Path,
    *,
    database_url: str | None = None,
    label: str = "classpulse",
) -> Path:
    url = database_url or settings.DATABASE_URL
    backend = make_url(url).get_backend_name()
    dest = Path(dest_dir).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    if backend == "sqlite":
        source = _sqlite_path(url)
        if not source.is_file():
            raise FileNotFoundError(f"SQLite database not found: {source}")
        out = dest / f"{label}-{stamp}.sqlite3"
        src = sqlite3.connect(str(source))
        dst = sqlite3.connect(str(out))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        check = sqlite_integrity_check(out)
        if check != "ok":
            raise RuntimeError(f"Backup integrity check failed: {check}")
        return out

    if backend in ("postgresql", "postgres"):
        out = dest / f"{label}-{stamp}.dump"
        conn, env = _postgres_conn(url)
        _run_pg_tool(
            ["pg_dump", "--format=custom", "--no-owner", "--file", str(out), "--dbname", conn],
            env,
        )
        return out

    raise ValueError(f"Unsupported database backend for backup: {backend}")


def restore_database(
    backup_file: str | Path,
    *,
    database_url: str | None = None,
    overwrite: bool = False,
) -> dict:
    url = database_url or settings.DATABASE_URL
    backend = make_url(url).get_backend_name()
    source = Path(backup_file).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Backup file not found: {source}")

    if backend == "sqlite":
        target = _sqlite_path(url)
        if target == source:
            raise ValueError("Backup file and target database are the same file")
        if target.exists() and not overwrite:
            raise FileExistsError(
                f"Target database already exists: {target} (pass overwrite=True to replace it)"
            )
        check = sqlite_integrity_check(source)
        if check != "ok":
            raise RuntimeError(f"Backup integrity check failed: {check}")
        src = sqlite3.connect(str(source))
        dst = sqlite3.connect(str(target))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return {"backend": "sqlite", "target": str(target), "backup": str(source)}

    if backend in ("postgresql", "postgres"):
        if not overwrite:
            raise ValueError(
                "Restoring into PostgreSQL replaces existing objects; pass overwrite=True to confirm"
            )
        conn, env = _postgres_conn(url)
        _run_pg_tool(
            ["pg_restore", "--clean", "--if-exists", "--no-owner", "--dbname", conn, str(source)],
            env,
        )
        return {"backend": "postgresql", "target": _describe_target(url), "backup": str(source)}

    raise ValueError(f"Unsupported database backend for restore: {backend}")
