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
