import json
from pathlib import Path
import subprocess
import sys


SCRIPT = Path(__file__).resolve().parents[1] / "sensor_reference.py"


def test_report_is_available_without_a_private_database(tmp_path):
    db = tmp_path / "missing.sqlite3"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--db", str(db), "--vst-report"],
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )
    report = json.loads(result.stdout)
    assert not db.exists()
    channels = report["monitor"]["channels"]
    assert len({c["id"] for c in channels}) == len(channels) == 10
    assert sum(c["unit"] is not None for c in channels) == 7
    statuses = {c["id"]: c for c in channels if c["unit"] is None}
    assert set(statuses) == {"throttle_state", "ac_compressor_state", "egr_status"}
    assert statuses["egr_status"]["condition"] == "electrically controlled EGR equipped"
    assert report["monitor"]["target_acquisition_status"] == "UNVERIFIED"
    assert report["dlc"]["target_support"]["high_speed"] == "UNVERIFIED"
    assert report["dlc"]["target_support"]["numeric_monitor_stream"] == "UNVERIFIED"
    assert report["flash_reference"]["inter_digit_gap_nominal_ms"] == 3000
    assert report["flash_reference"]["pulse_width_ms"] is None
    led = report["ignition_led_reference"]
    assert (led["on_approx_ms"], led["off_within_digit_approx_ms"]) == (500, 500)
    assert led["between_digits_ms"] == [2500, 3000]
    assert led["target_175_electrical_timing"] == "UNVERIFIED"
    for flag in ("vehicle_connection_approved", "active_commands_enabled", "dtc_clear_enabled"):
        assert report["target"][flag] is False


def test_940_monitor_and_flash_references_keep_protocol_inferences_unverified(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--spec", "vst"],
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )
    rows = {row["id"]: row for row in json.loads(result.stdout)["records"]}
    ea1 = rows["vst_monitor_740_940_ea1_idling"]["value"]
    assert ea1["display"] == "IDLING"
    assert (ea1["diagram_id_740_940"], ea1["diagram_id_200"]) == ("23 00085A", "23 00096A")
    assert ea1["display_threshold_v"] is ea1["update_period_ms"] is None

    inline = rows["vst_monitor_940_b230fd_inline_acquisition"]["value"]
    assert "branch box" in inline["connection_path"]
    assert inline["monitor_idle_contact_display_with_di_only"] is True
    assert inline["monitor_idle_source_when_both_modules_connected"] is None
    assert inline["idling_dlc_request"] is inline["idling_dlc_response_encoding"] is None

    flash = rows["vst_940_b230ft_historical_flash_format"]["value"]
    assert flash["digit_count"] == 3 and flash["digit_range"] == [1, 9]
    assert flash["inter_digit_gap_nominal_ms"] == 3000
    assert flash["inter_digit_gap_tolerance_ms"] is None
    assert flash["sockets"] == {"2": "MFI", "6": "ignition"}
    assert set(flash["control_functions"]) == {"1", "2", "3"}
    assert all(value is None for value in rows["vst_dlc_target_electrical_timing"]["value"].values())
    for key in ("vst_monitor_740_940_ea1_idling", "vst_monitor_940_b230fd_inline_acquisition",
                "vst_940_b230ft_historical_flash_format", "vst_ez116k_diagnostic_disturbance"):
        assert rows[key]["verification"] == {"status": "CONFIRMED", "target_status": "UNVERIFIED"}
