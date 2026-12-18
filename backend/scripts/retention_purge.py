"""Delete chat history and audit entries older than RETENTION_DAYS.

Run from cron or by hand:
    python scripts/retention_purge.py [--days N] [--dry-run]
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db import SessionLocal  # noqa: E402
from app.retention import purge_expired  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClassPulse data retention purge")
    parser.add_argument("--days", type=int, default=None, help="override RETENTION_DAYS")
    parser.add_argument("--dry-run", action="store_true", help="report what would be deleted")
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        summary = purge_expired(db, days=args.days, dry_run=args.dry_run)
    finally:
        db.close()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
