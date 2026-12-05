from itertools import permutations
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


def loss(earliest, latest=None, **overrides):
    timing = ({"t_us": earliest, "uncertainty_us": 5} if latest is None
              else {"interval_us": [earliest, latest]})
    return {"valid": True, "clipped": False, "gap_free": True, **timing, **overrides}


def timed(events, observations=None, **overrides):
    return {**capture({"key_in_run": True, **(observations or {})}, **overrides), "events": events}


def test_switched_power_leads_ignition_and_injection_while_rotation_persists():
    record = timed({
        "lh18_pulses_ok": loss(1050, 1060),
        "coil_primary_current_ok": loss(1021),
        "lh35_ok": loss(1000, 1010),
        "ezk6_ok": loss(1005, 1015),
    }, {"battery_supply_ok": True, "injection_expected": True})
    original = json.loads(json.dumps(record))
    result = analyze_stall(record)
    assert circuits(result) == ["switched_supply"]
    assert result["chronology"]["status"] == "LEAD_OBSERVED"
    assert result["chronology"]["event_intervals_us"]["coil_primary_current_ok"] == [1016, 1026]
    assert result["candidates"][0]["lead_events"] == ["ezk6_ok", "lh35_ok"]
    assert result["candidates"][0]["following_events"] == ["coil_primary_current_ok", "lh18_pulses_ok"]
    assert record == original


def test_battery_feed_can_lead_both_switched_rails():
    result = analyze_stall(timed({
        "lh35_ok": loss(1200, 1250),
        "ezk6_ok": loss(1205, 1255),
        "battery_supply_ok": loss(1000, 1100),
        "coil_primary_current_ok": loss(1300, 1350),
    }))
    assert circuits(result) == ["battery_supply"]


def test_ground_failure_before_cps_loss_takes_precedence_from_timing():
    result = analyze_stall(timed({
        "ecu_ground_ok": loss(1000, 1100),
        "cps_at_ezk_ok": loss(1300, 1350),
        "ezk17_ok": loss(1400, 1450),
    }, {"ezk_power_ok": True, "cps_at_ezk_ok": False}))
    assert circuits(result) == ["ecu_ground"]
    assert result["candidates"][0]["following_events"] == ["cps_at_ezk_ok", "ezk17_ok"]


def test_cps_requires_manual_signal_annotation_and_can_lead_a_later_ground_loss():
    record = timed({
        "ecu_ground_ok": loss(1400, 1450),
        "ezk17_ok": loss(1200, 1250),
        "cps_at_ezk_ok": loss(1000, 1100),
    }, {"ezk_power_ok": True, "ecu_ground_ok": False})
    assert circuits(analyze_stall(record)) == []
    record["observations"]["cps_at_ezk_ok"] = False
    result = analyze_stall(record)
    assert circuits(result) == ["crank_input"]
    assert result["candidates"][0]["observations"]["ecu_ground_ok"] is True


@pytest.mark.parametrize(("output", "effect", "circuit", "supply", "command"), [
    ("rsr_output_ok", "lh9_ok", "lh_relay_supply", "rsr_input_supply_ok", "lh21_system_command_ok"),
    ("pump_relay_output_ok", "pump_current_ok", "fuel_pump_feed",
     "pump_relay_input_supply_ok", "lh20_pump_command_ok"),
])
def test_relay_output_lead_preserves_input_and_command_observation(output, effect, circuit, supply, command):
    record = timed({output: loss(1000, 1100), effect: loss(1200, 1250)}, {supply: True})
    result = analyze_stall(record)
    assert circuits(result) == [circuit]
    assert result["candidates"][0]["observations"][supply] is True
    assert result["candidates"][0]["observations"][command] is None
    assert "릴레이 접점·코일·제어" in result["candidates"][0]["limitation"]
    record["observations"][command] = True
    assert analyze_stall(record)["candidates"][0]["observations"][command] is True


def test_proved_key_off_is_its_own_result_without_a_persistent_rotation_requirement():
    result = analyze_stall(timed({
        "key_in_run": loss(1000, 1100),
        "ezk6_ok": loss(1200, 1250),
    }, {"key_in_run": False}, independent_rotation_through_us=None))
    assert result["status"] == result["chronology"]["status"] == "KEY_OFF"
    assert result["chronology"]["context"]["key_in_run"] is False
    assert circuits(result) == []


def test_later_key_off_does_not_hide_an_earlier_qualified_event():
    result = analyze_stall(timed({
        "ecu_ground_ok": loss(1000, 1100),
        "cps_at_ezk_ok": loss(1300, 1350),
        "key_in_run": loss(1500, 1550),
    }, {"key_in_run": False}))
    assert circuits(result) == ["ecu_ground"]
    assert result["chronology"]["context"]["key_in_run"] is True


def test_signal_loss_after_key_off_cannot_qualify_as_an_effect_of_an_earlier_event():
    result = analyze_stall(timed({
        "ecu_ground_ok": loss(1000, 1100),
        "key_in_run": loss(1200, 1250),
        "cps_at_ezk_ok": loss(1300, 1350),
    }))
    assert result["chronology"]["status"] == "INDETERMINATE"
    assert circuits(result) == []


@pytest.mark.parametrize("second", ["key_in_run", "ecu_ground_ok"])
def test_touching_intervals_do_not_tie_break_with_factory_order(second):
    result = analyze_stall(timed({
        "cps_at_ezk_ok": loss(1000, 1100),
        second: loss(1100, 1150),
        "ezk17_ok": loss(1400, 1450),
    }, {"ezk_power_ok": True, "cps_at_ezk_ok": False}))
    assert circuits(result) == []
    assert result["chronology"]["status"] == "INDETERMINATE"
    assert result["chronology"]["issues"] == ["OVERLAPPING_LEAD_EVENTS"]


@pytest.mark.parametrize(("overrides", "issue"), [
    ({"valid": False}, "VALIDITY_UNVERIFIED"),
    ({"clipped": True}, "CLIPPED_OR_UNVERIFIED"),
    ({"gap_free": False}, "GAP_OR_UNVERIFIED"),
    ({"interval_us": [1100, 1000]}, "INVALID_TIMING_BOUNDS"),
    ({"interval_us": [False, 1000]}, "INVALID_TIMING_BOUNDS"),
    ({"interval_us": [4000, 4100]}, "OUTSIDE_OBSERVATION_WINDOW"),
])
def test_invalid_timed_events_never_fall_back_to_static_candidates(overrides, issue):
    record = timed({
        "cps_at_ezk_ok": loss(1000, 1100, **overrides),
        "ezk17_ok": loss(1200, 1250),
    }, {"cps_at_ezk_ok": False, "ezk_power_ok": True, "ecu_ground_ok": True})
    result = analyze_stall(record)
    assert result["chronology"]["status"] == "INDETERMINATE"
    assert result["chronology"]["event_issues"] == {"cps_at_ezk_ok": [issue]}
    assert circuits(result) == []


@pytest.mark.parametrize(("overrides", "issue"), [
    ({"history_complete": False}, "CAPTURE_HISTORY_UNVERIFIED"),
    ({"common_timebase": False}, "TIMEBASE_UNVERIFIED"),
    ({"independent_rotation_through_us": None}, "OBSERVATION_TIMING_UNVERIFIED"),
    ({"independent_rotation_through_us": 4100}, "ROTATION_NOT_ESTABLISHED_PAST_OBSERVATION"),
])
def test_unqualified_capture_has_no_timed_candidates(overrides, issue):
    result = analyze_stall(timed({"ecu_ground_ok": loss(1000, 1100), "ezk17_ok": loss(1200, 1250)}, **overrides))
    assert result["status"] == "NOT_TESTED"
    assert result["chronology"]["status"] == "INDETERMINATE"
    assert issue in result["chronology"]["issues"]
    assert circuits(result) == []


def test_expected_fuel_cut_does_not_lead_or_count_as_an_injection_fault():
    result = analyze_stall(timed({
        "lh18_pulses_ok": loss(1000, 1100),
        "ecu_ground_ok": loss(1200, 1250),
        "ezk17_ok": loss(1300, 1350),
    }, {"injection_expected": False}))
    assert circuits(result) == ["ecu_ground"]
    assert result["chronology"]["context"]["injection_expected"] is False
    assert result["candidates"][0]["following_events"] == ["ezk17_ok"]


@pytest.mark.parametrize(("field", "issue"), [
    ("history_complete", "CAPTURE_HISTORY_UNVERIFIED"), ("common_timebase", "TIMEBASE_UNVERIFIED"),
])
def test_key_off_requires_verified_capture_history_and_clock(field, issue):
    record = timed({"key_in_run": loss(1000, 1100), "ezk6_ok": loss(1200, 1250)},
                   {"key_in_run": False}, independent_rotation_through_us=None)
    if field == "history_complete":
        del record["capture"][field]
    else:
        record["capture"][field] = False
    result = analyze_stall(record)
    assert result["status"] == "NOT_TESTED"
    assert issue in result["issues"]
    assert circuits(result) == []


def test_ambiguous_lead_is_independent_of_event_order():
    events = {"cps_at_ezk_ok": loss(1000, 1100), "ecu_ground_ok": loss(1100, 1150),
              "ezk17_ok": loss(1400, 1450)}
    observations = {"ezk_power_ok": True, "cps_at_ezk_ok": False}
    for order in permutations(events.items()):
        result = analyze_stall(timed(dict(order), observations))
        assert result["chronology"]["lead_events"] == ["cps_at_ezk_ok", "ecu_ground_ok"]
        assert result["chronology"]["issues"] == ["OVERLAPPING_LEAD_EVENTS"]
        assert circuits(result) == []
    events["ecu_ground_ok"] = loss(1101, 1150)
    assert circuits(analyze_stall(timed(events, observations))) == ["crank_input"]


@pytest.mark.parametrize("signal", ["ezk_power_ok", "ecu_ground_ok", "cps_at_ezk_ok"])
@pytest.mark.parametrize("omit", [True, False])
def test_crank_static_rule_requires_explicit_observations(signal, omit):
    observations = {"ezk_power_ok": True, "ecu_ground_ok": True, "cps_at_ezk_ok": False}
    assert circuits(analyze_stall(capture(observations))) == ["crank_input"]
    if omit:
        del observations[signal]
    else:
        observations[signal] = None
    result = analyze_stall(capture(observations))
    assert circuits(result) == []
    assert result["status"] == "INCONCLUSIVE"
