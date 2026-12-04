import json
from pathlib import Path
import subprocess
import sys

import pytest

from driveability import analyze_driveability
from specifications import target_profile


ROOT = Path(__file__).resolve().parents[1]
START = {
    "engine_running_before": False, "engine_running_after": False,
    "start_attempted": True, "crankshaft_rotated_during_start": False,
}
STALL = {
    "engine_running_before": True, "engine_running_after": False,
    "start_attempted": False, "key_in_run": True, "battery_supply_ok": True,
    "injection_expected": True,
}


def record(observations):
    return {
        "provenance": "synthetic",
        "profile": target_profile(),
        "capture": {"history_complete": True, "common_timebase": True, "observation_window_verified": True},
        "observations": dict(observations),
    }


def loss(start, end):
    return {"interval_us": [start, end], "valid": True, "clipped": False, "gap_free": True}


def circuits(result):
    return [candidate["circuit"] for candidate in result["candidates"]]


def test_no_crank_restricts_inhibitor_candidate_to_observed_p_n_and_bracketed_loss():
    data = record({**START, "battery_supply_ok": True, "key50_source_ok": True, "inhibitor_input_ok": True,
                   "inhibitor_output_ok": False, "starter_terminal50_ok": False, "selector_p_or_n": True})
    report = analyze_driveability(data)
    assert report["symptom"] == "NO_CRANK"
    assert circuits(report) == ["starter_inhibitor"]
    assert report["status"] == "SUSPECTED"
    assert report["vehicle_connection_approved"] is report["cause_confirmed"] is False
    assert len(report["next_checks"]) == 3
    for value, issue in ((None, "SELECTOR_POSITION_UNVERIFIED"), (False, "INHIBIT_EXPECTED_OUTSIDE_P_N")):
        data["observations"]["selector_p_or_n"] = value
        report = analyze_driveability(data)
        assert report["issues"] == [issue]
        assert circuits(report) == []
    data["observations"].update(selector_p_or_n=True, key50_source_ok=None, lh30_high=True)
    report = analyze_driveability(data)
    assert report["issues"] == ["KEY50_SOURCE_UNVERIFIED"]
    assert not report["candidates"]


def test_lh30_high_never_supplies_independent_start_or_rotation_evidence():
    result = analyze_driveability(record({"lh30_high": True, "lh1_ok": True}))
    assert result["symptom"] == "UNDETERMINED"
    assert result["status"] == "NOT_TESTED"
    result = analyze_driveability(record({**START, "lh30_high": True, "battery_supply_ok": True}))
    assert result["symptom"] == "NO_CRANK"
    assert result["status"] == "INCONCLUSIVE"
    assert result["lh30_shared_node_high"] is True
    assert not result["candidates"]


def test_conflicting_starter_path_measurements_withhold_candidates():
    data = record({**START, "battery_supply_ok": True, "key50_source_ok": False, "starter_terminal50_ok": True})
    result = analyze_driveability(data)
    assert result["issues"] == ["START_PATH_OBSERVATIONS_CONFLICT"]
    assert not result["candidates"]


def test_cranking_no_start_combines_independent_rotation_with_existing_circuit_checks():
    data = record({**START, "crankshaft_rotated_during_start": True, "ezk_power_ok": True,
                   "ecu_ground_ok": True, "cps_at_ezk_ok": False, "lh30_high": True})
    result = analyze_driveability(data)
    assert result["symptom"] == "CRANK_NO_START"
    assert circuits(result) == ["crank_input"]
    assert result["capture_evidence"] == "SIMULATED"
    assert not result["cause_confirmed"]


def test_cranking_no_start_checks_15r_in_start_even_without_run_position():
    data = record({**START, "crankshaft_rotated_during_start": True, "key_in_run": False,
                   "battery_supply_ok": True, "lh35_ok": False, "ezk6_ok": False})
    result = analyze_driveability(data)
    assert circuits(result) == ["switched_supply"]


def test_running_stall_reuses_bounded_event_chronology_and_preserves_key_off():
    data = record(STALL)
    data["capture"].update(observation_end_us=500, independent_rotation_through_us=700, uncertainty_us=10)
    data["events"] = {"lh35_ok": loss(198, 202), "ezk6_ok": loss(199, 203),
                      "ezk16_ok": loss(310, 315), "lh18_pulses_ok": loss(320, 330)}
    result = analyze_driveability(data)
    assert result["symptom"] == "RUNNING_STALL"
    assert result["chronology"]["status"] == "LEAD_OBSERVED"
    assert circuits(result) == ["switched_supply"]
    data["events"]["key_in_run"] = loss(100, 110)
    for key_state in (True, False, None):
        data["observations"]["key_in_run"] = key_state
        result = analyze_driveability(data)
        assert result["symptom"] == result["status"] == "KEY_OFF"
        assert not result["candidates"]
    data["events"]["key_in_run"] = loss(199, 203)
    result = analyze_driveability(data)
    assert result["symptom"] == "UNDETERMINED"
    assert "KEY_RUN_AT_LOSS_UNVERIFIED" in result["issues"]
    assert not result["candidates"]


@pytest.mark.parametrize("observations,field,issue", [
    (START, "history_complete", "CAPTURE_HISTORY_UNVERIFIED"),
    (STALL, "common_timebase", "TIMEBASE_UNVERIFIED"),
    (START, "observation_window_verified", "OBSERVATION_WINDOW_UNVERIFIED"),
    ({**START, "crankshaft_rotated_during_start": None}, None, "EPISODE_STATE_OR_INDEPENDENT_ROTATION_UNVERIFIED"),
    ({**STALL, "key_in_run": False}, None, "KEY_RUN_UNVERIFIED_OR_OFF"),
])
def test_unqualified_capture_does_not_emit_circuit_checks(observations, field, issue):
    data = record(observations)
    if field:
        data["capture"][field] = False
    result = analyze_driveability(data)
    assert result["issues"] == [issue]
    assert result["symptom"] == "UNDETERMINED"
    assert not result["candidates"] and not result["next_checks"]


def test_offline_cli_accepts_driveability_only_outside_repo_root(tmp_path):
    path = tmp_path / "capture.json"
    path.write_text(json.dumps({"driveability": record(START)}), encoding="utf-8")
    output = subprocess.check_output(
        [sys.executable, "-E", str(ROOT / "prototype/offline_extensions.py"), str(path)], cwd=tmp_path,
    )
    assert json.loads(output)["driveability"]["symptom"] == "NO_CRANK"


def test_other_vehicle_profiles_and_successful_attempts_leave_diagnosis_unevaluated():
    data = record(START)
    for profile in (None, {**target_profile(), "engine": "B230FT"}):
        data["profile"] = profile
        result = analyze_driveability(data)
        assert result["issues"] == ["TARGET_PROFILE_MISMATCH"]
        assert not result["next_checks"]
    data = record({**START, "engine_running_after": True, "crankshaft_rotated_during_start": True})
    assert analyze_driveability(data)["status"] == "OUT_OF_SCOPE"
