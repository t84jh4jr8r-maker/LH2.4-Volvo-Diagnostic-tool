import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

from specifications import DOMAINS, load_catalog, load_domain


REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path):
    shutil.copy2(REPO / "sensor_reference.py", tmp_path)
    shutil.copytree(REPO / "specifications", tmp_path / "specifications",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path


def query(checkout, *args):
    return subprocess.run(
        [sys.executable, "sensor_reference.py", *args], cwd=checkout,
        capture_output=True, text=True,
    )


def test_source_cited_observations_are_available_without_the_private_db(checkout):
    result = query(checkout, "--signal", "crank")
    assert result.returncode == 0
    rows = json.loads(result.stdout)
    assert rows
    assert all(row["signal"] == "crank" and row["target_status"] == "UNVERIFIED"
               for row in rows)
    assert any(row["pin"] == 23 and "GD3" in row["source_citation"] for row in rows)
    assert all(row["source_image"] is None or row["source_image"].startswith("https://")
               for row in rows)
    assert not (checkout / ".local").exists()


def test_catalog_contains_all_domains_and_keeps_existing_observations(checkout):
    catalog = load_catalog()
    assert len(catalog) == 16
    assert json.loads(query(checkout, "--list-specs").stdout) == list(DOMAINS)
    result = query(checkout, "--spec", "cps", "--db", "missing.sqlite")
    assert result.returncode == 0
    assert json.loads(result.stdout) == catalog["cps"]
    assert not (checkout / "missing.sqlite").exists()
    cranking = next(record for record in catalog["cps"]["records"]
                    if record["conditions"]["operating_state"].startswith("cranking;"))
    assert cranking["value"] == {"minimum": 0.5}
    assert cranking["unit"] == "V AC"
    assert cranking["verification"]["target_status"] == "UNVERIFIED"

    rows = json.loads(query(checkout).stdout)
    assert len(rows) == 53
    assert len({row["signal"] for row in rows}) == 15
    assert {row["target_status"] for row in rows} == {"UNVERIFIED"}


def test_loader_rejects_a_source_without_locator_and_a_claim_of_verified_unknown(tmp_path):
    domain = load_domain("cps")
    path = tmp_path / "cps.json"
    record = domain["records"][0]
    source = record.pop("source")
    path.write_text(json.dumps(domain), encoding="utf-8")
    with pytest.raises(ValueError, match="source title and locator"):
        load_domain("cps", tmp_path)
    record["source"] = source
    record["value"] = None
    record["verification"]["target_status"] = "VEHICLE_VERIFIED"
    path.write_text(json.dumps(domain), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown values must have UNVERIFIED target status"):
        load_domain("cps", tmp_path)


def test_existing_default_db_is_used_and_missing_explicit_db_still_errors(checkout):
    db_path = checkout / ".local" / "evidence.sqlite3"
    db_path.parent.mkdir()
    with sqlite3.connect(db_path) as db:
        db.executescript("""
            CREATE TABLE research_evidence (
                id TEXT, applicability TEXT, revision TEXT, locator TEXT
            );
            INSERT INTO research_evidence VALUES ('test', 'test scope', 'test hash', 'fixture');
            CREATE TABLE sensor_reference_observations (
                signal TEXT, module TEXT, pin INTEGER, operating_condition TEXT,
                reference_point TEXT, observation TEXT, target_status TEXT, source_id TEXT,
                note TEXT
            );
            INSERT INTO sensor_reference_observations VALUES (
                'test', 'module', 1, 'condition', 'point', 'reading', 'UNVERIFIED', 'test', NULL
            );
        """)
    implicit = query(checkout, "--signal", "test")
    explicit = query(checkout, "--signal", "test", "--db", str(db_path))
    assert implicit.returncode == explicit.returncode == 0
    assert implicit.stdout == explicit.stdout
    assert json.loads(implicit.stdout)[0]["source_image"] == "fixture"

    missing_path = checkout / "missing.sqlite3"
    missing = query(checkout, "--signal", "crank", "--db", str(missing_path))
    assert missing.returncode == 1
    assert "sensor reference:" in missing.stderr
    assert not missing_path.exists()
