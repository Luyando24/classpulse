"""Restore a ClassPulse backup. Overwriting an existing target requires --yes.

    python scripts/restore_db.py BACKUP_FILE [--database-url URL] [--yes]
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.backup import restore_database  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClassPulse database restore")
    parser.add_argument("backup", help="path to the backup file")
    parser.add_argument("--database-url", default=None, help="override DATABASE_URL")
    parser.add_argument("--yes", action="store_true", help="confirm overwriting the target database")
    args = parser.parse_args(argv)

    result = restore_database(args.backup, database_url=args.database_url, overwrite=args.yes)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
