"""Back up the ClassPulse database (SQLite file copy or PostgreSQL pg_dump).

    python scripts/backup_db.py [--out-dir DIR] [--database-url URL]
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.backup import backup_database, sqlite_integrity_check  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClassPulse database backup")
    parser.add_argument("--out-dir", default=str(BACKEND_DIR.parent / "backups"))
    parser.add_argument("--database-url", default=None, help="override DATABASE_URL")
    parser.add_argument("--label", default="classpulse")
    args = parser.parse_args(argv)

    backup = backup_database(args.out_dir, database_url=args.database_url, label=args.label)
    info = {"backup": str(backup), "bytes": backup.stat().st_size}
    if backup.suffix == ".sqlite3":
        info["integrity"] = sqlite_integrity_check(backup)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
