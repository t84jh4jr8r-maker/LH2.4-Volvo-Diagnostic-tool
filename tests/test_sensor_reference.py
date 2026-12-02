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


def test_ect_research_documents_source_references_without_enabling_target_conversion(checkout):
    result = query(checkout, "--spec", "ect")
    assert result.returncode == 0
    rows = {row["id"]: row for row in json.loads(result.stdout)["records"]}
    assert rows["ect_ecu_voltage_reference_points"]["value"] == {
        "lh": {"sensor_terminal": 1, "reference_point": "LH 5"},
        "ezk": {"sensor_terminal": 2, "reference_point": "EZK 20"},
    }
    assert rows["ect_ezk_unplugged_harness_reference"]["source"]["locator"] == "FF2, 인쇄 104쪽"
    codes = rows["ect_historical_dtm1"]["value"]
    assert [(codes[module]["socket"], codes[module]["code"]) for module in ("lh", "ezk")] == [
        ("A2", "1-2-3"), ("A6", "2-2-4"),
    ]
    assert rows["ect_lh_connected_voltage_conversion"]["value"] is None
    assert rows["ect_cluster_sender_candidates"]["value"]["transfer_function"] is None
    firmware = rows["ect_r12_firmware_research"]["value"]
    assert firmware["ezk175_image_in_pinned_upstream"] is False
    assert firmware["lh935_ect_adc_channel"] is firmware["ezk175_transfer_function"] is None
    assert all(row["verification"]["target_status"] == "UNVERIFIED" for row in rows.values())


def test_vst_capabilities_keep_target_transport_and_commands_disabled(checkout):
    result = query(checkout, "--capabilities")
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert [(module["ecu_part_number"], module["socket"]) for module in report["modules"]] == [
        ("0280000935", "A2"), ("0227400175", "A6"),
    ]
    for module in report["modules"]:
        operations = {operation["operation"]: operation for operation in module["operations"]}
        assert {"read_dtc", "clear_dtc", "cycle_actuators", "high_speed"} <= operations.keys()
        for operation in operations.values():
            assert operation["target_support"] == "UNKNOWN"
            assert operation["live_implementation"] == "UNSUPPORTED"
            assert operation["enabled"] is False
    assert report["offline"]["decode_recorded_flash"] == "SUPPORTED"
    assert {key for key, value in report["safety"].items() if value} == {"electrical_validation_required"}
    vst = load_domain("vst")
    by_id = {record["id"]: record for record in vst["records"]}
    for key in ("vst_lh_flash_historical_static_voltage", "vst_lh_flash_reference_button_duration",
                "vst_running_test_b230fd_low_speed_limits"):
        assert by_id[key]["verification"] == {"status": "CONFIRMED", "target_status": "UNVERIFIED"}
    assert all(value is None for value in by_id["vst_dlc_target_electrical_timing"]["value"].values())


def test_channel_safety_reports_pin_evidence_with_unknown_electrical_limits(checkout):
    result = query(checkout, "--channel-safety")
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report["vehicle_connection_approved"] is False
    channels = {channel["channel_id"]: channel for channel in report["channels"]}
    assert len(channels) == len(report["channels"]) == 31
    assert channels["cps"]["target_connector_pin"] == ["EZK 10", "EZK 23"]
    assert channels["ac_request_compressor"]["target_connector_pin"] is None
    assert "powerstage_terminal_roles" in channels["coil_primary_switching"]["evidence_ids"]
    for channel in channels.values():
        assert channel["status"] == "UNVERIFIED"
        assert channel["nominal_voltage_range"] is channel["transient_voltage_range"] is None
        assert channel["min_input_impedance"] is channel["filter_transfer_function"] is None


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
