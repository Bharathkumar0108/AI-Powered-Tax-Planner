"""Online-safe SQLite backup and integrity-check utility.

Usage:
    python scripts/backup_db.py
    python scripts/backup_db.py --source instance/tax_saving_assistant.db --dest-dir backups
    python scripts/backup_db.py --restore backups/tax_saving_assistant_YYYYMMDD_HHMMSS.db --target instance/tax_saving_assistant.db
"""

import argparse
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def backup_sqlite(source_path: Path, dest_dir: Path) -> Path:
    if not source_path.is_file():
        raise FileNotFoundError(f"Source database not found: {source_path}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = dest_dir / f"{source_path.stem}_{timestamp}.db"

    with closing(sqlite3.connect(str(source_path))) as src, closing(sqlite3.connect(str(backup_path))) as dst:
        src.backup(dst)

    with closing(sqlite3.connect(str(backup_path))) as check:
        integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            check.close()
            backup_path.unlink(missing_ok=True)
            raise RuntimeError(f"Backup integrity check failed: {integrity}")

    return backup_path


def restore_sqlite(backup_path: Path, target_path: Path) -> None:
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    with closing(sqlite3.connect(str(backup_path))) as verify:
        integrity = verify.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"Refusing to restore corrupt backup: {integrity}")

    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        safety_copy = target_path.with_suffix(".pre_restore.bak")
        with closing(sqlite3.connect(str(target_path))) as cur, closing(sqlite3.connect(str(safety_copy))) as bak:
            cur.backup(bak)

    with closing(sqlite3.connect(str(backup_path))) as src, closing(sqlite3.connect(str(target_path))) as dst:
        src.backup(dst)


def main() -> None:
    parser = argparse.ArgumentParser(description="Safe SQLite backup and restore utility.")
    parser.add_argument("--source", default="instance/tax_saving_assistant.db")
    parser.add_argument("--dest-dir", default="backups")
    parser.add_argument("--restore", help="Path to backup .db file to restore")
    parser.add_argument("--target", default="instance/tax_saving_assistant.db")
    args = parser.parse_args()

    if args.restore:
        restore_sqlite(Path(args.restore), Path(args.target))
        print(f"Restored {args.restore} -> {args.target} (safety copy saved as .pre_restore.bak).")
    else:
        out = backup_sqlite(Path(args.source), Path(args.dest_dir))
        print(f"Backup created and verified: {out}")


if __name__ == "__main__":
    main()
