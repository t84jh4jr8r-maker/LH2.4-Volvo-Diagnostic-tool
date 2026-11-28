import json
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[1] / "checkpoint.py"


def run_checkpoint(db, *args, check=True):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--db", str(db), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def test_progress_persists_across_processes(tmp_path):
    db = tmp_path / "state" / "checkpoints.sqlite3"
    assert json.loads(run_checkpoint(db, "list").stdout) == []

    run_checkpoint(db, "save", "environment", "in_progress", "--note", "도구 검사")
    run_checkpoint(db, "save", "documentation", "pending")
    run_checkpoint(db, "save", "environment", "done", "--next-step", "검증")

    latest = json.loads(run_checkpoint(db, "list").stdout)
    assert [(row["task"], row["status"]) for row in latest] == [
        ("documentation", "pending"),
        ("environment", "done"),
    ]
    assert latest[1]["next_step"] == "검증"

    history = json.loads(run_checkpoint(db, "history", "environment").stdout)
    assert [row["status"] for row in history] == ["in_progress", "done"]
    assert history[0]["note"] == "도구 검사"


def test_invalid_save_keeps_database_unchanged(tmp_path):
    db = tmp_path / "checkpoints.sqlite3"
    assert run_checkpoint(db, "save", "environment", "invalid", check=False).returncode == 2
    assert run_checkpoint(db, "save", "", "pending", check=False).returncode == 1
    assert json.loads(run_checkpoint(db, "list").stdout) == []
