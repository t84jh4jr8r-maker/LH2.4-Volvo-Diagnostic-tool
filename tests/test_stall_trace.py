import json
from pathlib import Path
import subprocess
import sys

import pytest

from stall_trace import analyze_stall


SCRIPT = Path(__file__).resolve().parents[1] / "stall_trace.py"


def capture(observations, **overrides):
    return {
        "capture": {
            "history_complete": True,
            "common_timebase": True,
            "observation_end_us": 4000,
            "independent_rotation_through_us": 5000,
            "uncertainty_us": 50,
            **overrides,
        },
        "observations": observations,
    }


def circuits(result):
    assert result["cause_confirmed"] is False
    return [candidate["circuit"] for candidate in result["candidates"]]


@pytest.mark.parametrize("overrides", [
    {"history_complete": False},
    {"common_timebase": False},
    {"independent_rotation_through_us": 3999},
    {"independent_rotation_through_us": 4100},
    {"uncertainty_us": None},
])
def test_capture_loss_and_ambiguous_stopping_do_not_generate_candidates(overrides):
    data = capture({"ezk_power_ok": True, "ecu_ground_ok": True, "cps_at_ezk_ok": False}, **overrides)
    result = analyze_stall(data)
    assert result["status"] == "NOT_TESTED"
    assert circuits(result) == []


def test_cps_suspicion_requires_its_module_feed_and_ground_evidence():
    data = capture({"cps_at_ezk_ok": False, "ecu_ground_ok": True})
    assert analyze_stall(data)["status"] == "INCONCLUSIVE"
    data["observations"]["ezk_power_ok"] = True
    assert circuits(analyze_stall(data)) == ["crank_input"]


def test_rpm_present_at_ezk_and_absent_at_lh_points_to_interconnect():
    data = capture({"ezk17_ok": True, "lh1_ok": False, "ecu_ground_ok": True})
    assert circuits(analyze_stall(data)) == ["rpm_to_lh"]


def test_absent_injector_pulses_are_only_matched_when_injection_is_expected():
    data = capture({"lh_power_ok": True, "ecu_ground_ok": True, "lh1_ok": True, "lh18_pulses_ok": False})
    for state in (None, False):
        data["observations"]["injection_expected"] = state
        assert circuits(analyze_stall(data)) == []
    data["observations"]["injection_expected"] = True
    assert circuits(analyze_stall(data)) == ["injection_command"]


def test_pump_command_voltage_and_pressure_have_separate_evidence():
    data = capture({"lh20_pump_command_ok": True})
    assert circuits(analyze_stall(data)) == []
    data["observations"]["pump_supply_ok"] = False
    assert circuits(analyze_stall(data)) == ["fuel_pump_feed"]
    data["observations"].update(pump_supply_ok=True, pump_current_ok=False)
    assert circuits(analyze_stall(data)) == ["fuel_pump_current"]
    data["observations"].update(pump_current_ok=True, fuel_pressure_ok=False)
    assert circuits(analyze_stall(data)) == ["fuel_pressure"]


def test_injector_command_can_survive_loss_of_the_separate_common_feed():
    data = capture({"lh18_pulses_ok": True, "injector_supply_ok": False})
    assert circuits(analyze_stall(data)) == ["injector_feed"]


def test_bad_observation_values_cannot_look_like_a_missing_signal():
    with pytest.raises(ValueError, match="true, false, or null"):
        analyze_stall(capture({"cps_at_ezk_ok": 0}))


def test_ignition_primary_needs_the_power_stage_feed_in_addition_to_coil_supply():
    data = capture({
        "coil_supply_ok": True, "stage5_trigger_ok": True,
        "stage_ground_ok": True, "coil_primary_current_ok": False,
    })
    assert circuits(analyze_stall(data)) == []
    data["observations"]["stage_supply_ok"] = True
    assert circuits(analyze_stall(data)) == ["ignition_primary"]


def test_cli_returns_the_candidate_and_lookup_basis(tmp_path):
    record = tmp_path / "before_stall.json"
    record.write_text(json.dumps(capture({
        "coil_supply_ok": True, "stage5_trigger_ok": True, "stage_supply_ok": True,
        "stage_ground_ok": True, "coil_primary_current_ok": False,
    })), encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(record)], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert circuits(report) == ["ignition_primary"]
    assert "TP32053/1 GC" in report["candidates"][0]["evidence"]


def cps_capture(samples, **overrides):
    return {
        "samples": samples,
        "max_interval_us": 10,
        "calibration_verified": True,
        "simultaneous_verified": True,
        "reference_verified": True,
        "capture_integrity_verified": True,
        **overrides,
    }


def test_cli_summarizes_cps_amplitude_without_inferring_a_crank_fault():
    data = capture({"ezk_power_ok": True, "ecu_ground_ok": True, "ezk17_ok": False})
    data["cps_capture"] = cps_capture([
        {"t_us": 3995, "v10": 3.0, "v23": 2.0},
        {"t_us": 3997, "v10": 2.0, "v23": 3.0},
        {"t_us": 4000, "v10": 2.0, "v23": 3.0},
    ])
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], input=json.dumps(data), capture_output=True, text=True, check=True,
    )
    report = json.loads(result.stdout)
    assert report["status"] == "INCONCLUSIVE"
    assert circuits(report) == []
    voltage = report["cps_voltage"]
    assert voltage["status"] == "QUALIFIED_CAPTURE_ONLY"
    assert (voltage["sample_start_us"], voltage["sample_end_us"]) == (3995, 4000)
    assert voltage["observed_diff_vpp"] == 2.0
    assert voltage["observed_cm_min_v"] == voltage["observed_cm_max_v"] == 2.5
    assert voltage["calculated_diff_ac_rms_v"] == pytest.approx((28 / 75) ** 0.5)
    assert voltage["oem_meter_equivalence_verified"] is False
    assert voltage["sensor_max_rating_v"] is None
    assert voltage["vehicle_connection_approved"] is False


def test_cps_rms_retains_small_amplitude_with_a_large_dc_offset():
    record = {"cps_capture": cps_capture([
        {"t_us": 0, "v10": 0, "v23": 10**9 - 1},
        {"t_us": 10, "v10": 0, "v23": 10**9 + 1},
    ])}
    result = analyze_stall(record)
    assert result["status"] == "NOT_TESTED"
    assert result["cps_voltage"]["calculated_diff_ac_rms_v"] == pytest.approx(1 / 3**0.5)


def test_cps_gap_and_clipping_leave_only_partial_calculations():
    record = {"cps_capture": cps_capture([
        {"t_us": 0, "v10": 0, "v23": -1},
        {"t_us": 5, "v10": 0, "v23": 1},
        {"t_us": 20, "v10": 0, "v23": 100, "clipped": True},
        {"t_us": 25, "v10": None, "v23": 13},
        {"t_us": 30, "v10": 0, "v23": 1},
        {"t_us": 50, "v10": 0, "v23": 4},
    ], reference_verified=False)}
    voltage = analyze_stall(record)["cps_voltage"]
    assert voltage["status"] == "UNQUALIFIED_CAPTURE"
    assert voltage["invalid_or_clipped"] == 2
    assert voltage["gap_intervals"] == 4
    assert voltage["unverified_checks"] == ["reference_verified"]
    assert voltage["integrated_duration_us"] == 5
    assert voltage["observed_diff_max_v"] == 4.0
    assert voltage["calculated_diff_ac_rms_v"] == pytest.approx(1 / 3**0.5)


def test_cps_boolean_voltage_is_rejected():
    record = {"cps_capture": cps_capture([{"t_us": 0, "v10": True, "v23": 0}])}
    with pytest.raises(ValueError, match="voltages must be numbers or null"):
        analyze_stall(record)
