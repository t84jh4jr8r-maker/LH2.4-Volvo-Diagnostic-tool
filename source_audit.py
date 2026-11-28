"""Inventory a pinned Git tree in resumable batches without copying its files."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import subprocess


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parent / ".local/evidence.sqlite3")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")

    commit = git(args.repo, "rev-parse", "--verify", args.revision + "^{commit}").decode().strip()
    tree = git(args.repo, "ls-tree", "-rz", "--full-tree", commit).split(b"\0")[:-1]
    args.db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(args.db, timeout=10)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS source_files (
                commit_id TEXT NOT NULL,
                path BLOB NOT NULL,
                mode TEXT NOT NULL,
                object_type TEXT NOT NULL,
                object_id TEXT NOT NULL,
                byte_count INTEGER,
                sha256 TEXT,
                PRIMARY KEY (commit_id, path)
            )
        """)
        existing = {
            row[0] for row in db.execute(
                "SELECT path FROM source_files WHERE commit_id = ?", (commit,)
            )
        }
        added = 0
        for entry in tree:
            metadata, path = entry.split(b"\t", 1)
            if path in existing:
                continue
            mode, object_type, object_id = metadata.decode("ascii").split()
            byte_count = digest = None
            if object_type == "blob":
                contents = git(args.repo, "cat-file", "blob", object_id)
                byte_count = len(contents)
                digest = hashlib.sha256(contents).hexdigest()
            with db:
                result = db.execute("""
                    INSERT INTO source_files VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (commit_id, path) DO NOTHING
                """, (commit, path, mode, object_type, object_id, byte_count, digest))
            added += result.rowcount
            if added >= args.limit:
                break
        total = db.execute(
            "SELECT count(*) FROM source_files WHERE commit_id = ?", (commit,)
        ).fetchone()[0]
    print(f"{commit}: {total}/{len(tree)} entries recorded ({added} added)")


if __name__ == "__main__":
    main()
