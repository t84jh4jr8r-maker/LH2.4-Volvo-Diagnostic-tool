"""Persist append-only project progress in a local SQLite database."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

DEFAULT_DB = Path(__file__).resolve().parent / ".local" / "checkpoints.sqlite3"
STATUSES = ("pending", "in_progress", "blocked", "done")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("save")
    save.add_argument("task")
    save.add_argument("status", choices=STATUSES)
    save.add_argument("--note", default="")
    save.add_argument("--next-step", default="")
    commands.add_parser("list")
    history = commands.add_parser("history")
    history.add_argument("task")
    args = parser.parse_args()

    try:
        args.db.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(args.db, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    id INTEGER PRIMARY KEY,
                    task TEXT NOT NULL CHECK (length(trim(task)) > 0),
                    status TEXT NOT NULL CHECK (status IN (
                        'pending', 'in_progress', 'blocked', 'done'
                    )),
                    note TEXT NOT NULL,
                    next_step TEXT NOT NULL,
                    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            if args.command == "save":
                db.execute("""
                    INSERT INTO checkpoints (task, status, note, next_step)
                    VALUES (?, ?, ?, ?)
                """, (args.task, args.status, args.note, args.next_step))
                return
            if args.command == "history":
                rows = db.execute("""
                    SELECT * FROM checkpoints WHERE task = ? ORDER BY id
                """, (args.task,))
            else:
                rows = db.execute("""
                    SELECT * FROM checkpoints WHERE id IN (
                        SELECT max(id) FROM checkpoints GROUP BY task
                    ) ORDER BY task
                """)
            print(json.dumps([dict(row) for row in rows], ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"checkpoint: {error}\n")


if __name__ == "__main__":
    main()
