"""Offline IAC waveform observations and separately scoped reference checks."""

import math
from statistics import median

from component_observation import (
    bounds, claim_value, normalize_part, qualified_samples, require_number, result, transitions,
)


PART = "0280140516"
COIL_REFERENCE = "iac_valve_coil_resistance_reference"
CURRENT_REFERENCE = "iac_historical_dtc_open_current_condition"
SUPPLY_PATH = "iac_na_supply_and_driver_path"
DMM_REFERENCE = "iac_r9_iac_dmm"
VST_REFERENCE = "iac_r9_iac_vst"
DUTY_REFERENCE = "iac_r9_iac_duty_regions"
TIMER_REFERENCE = "iac_r9_iac_timer"
FAN_REFERENCE = "iac_r9_iac_fan"


def _phase(rows, start, end, supports_state):
    duration = rows[end]["t_us"] - rows[start]["t_us"]
    support = sum(supports_state(row["lh33_v"]) for row in rows[start:end])
    gap = max(rows[i]["t_us"] - rows[i - 1]["t_us"] for i in range(start, end + 1))
    return duration, support, gap


def pwm_capture(rec):
    """Summarize fully observed falling–rising–falling cycles on the shared clock."""
    rows, issues = qualified_samples(rec, ("lh33_v",))
    low = require_number(rec.get("low_v"), "low threshold")
    high = require_number(rec.get("high_v"), "high threshold")
    if low >= high:
        raise ValueError("hysteresis thresholds must be ordered")
    out = result(
        "NOT_TESTED", issues=list(issues), frequency_hz=None, active_low_duty_pct=None,
        frequency_is_oem_pass_fail=False, peak_is_clamp_rating=False, aliasing_excluded=False,
        thresholds_are_user_supplied=True, source_ids=[TIMER_REFERENCE],
    )
    if issues:
        return out

    indices = {row["t_us"]: i for i, row in enumerate(rows)}
    edges = [(indices[t], state) for t, state in transitions(rows, "lh33_v", low, high)]
    periods, on_times, phase_counts, sample_gaps = [], [], [], []
    insufficient_resolution = False
    for (start, start_state), (rise, rise_state), (end, end_state) in zip(edges, edges[1:], edges[2:]):
        if (start_state, rise_state, end_state) != (0, 1, 0):
            continue
        low_us, low_count, low_gap = _phase(rows, start, rise, lambda v: v <= low)
        high_us, high_count, high_gap = _phase(rows, rise, end, lambda v: v >= high)
        period = low_us + high_us
        cycle_gap = max(low_gap, high_gap)
        insufficient_resolution |= (
            min(low_count, high_count) < 3 or low_count + high_count < 20
            or low_us < 3 * low_gap or high_us < 3 * high_gap or period < 20 * cycle_gap
        )
        periods.append(period)
        on_times.append(low_us)
        phase_counts.append((low_count, high_count))
        sample_gaps.append(cycle_gap)

    out.update(
        observed_min_v=min(row["lh33_v"] for row in rows),
        observed_max_v=max(row["lh33_v"] for row in rows),
        observed_edges=len(edges), complete_cycles=len(periods),
    )
    if len(periods) < 3:
        out["issues"].append("INSUFFICIENT_COMPLETE_CYCLES")
    if insufficient_resolution:
        out["issues"].append("INSUFFICIENT_TIME_RESOLUTION")
    if out["issues"]:
        return out

    out.update(
        status="QUALIFIED_CAPTURE_ONLY", frequency_hz=1e6 / median(periods),
        active_low_duty_pct=100 * sum(on_times) / sum(periods),
        period_us_range=[min(periods), max(periods)], edge_quantization_bound_us=max(sample_gaps),
        min_low_samples=min(count for count, _ in phase_counts),
        min_high_samples=min(count for _, count in phase_counts),
        frequency_candidate_hz=claim_value("iac", TIMER_REFERENCE)["candidate_hz"],
    )
    return out


def iac_opening_reference(record):
    if normalize_part(record.get("part")) != PART:
        return result("NOT_TESTED", reason="PART_MISMATCH")
    duty = require_number(record.get("active_low_duty_pct"), "duty", 0, 100)
    supply = require_number(record.get("supply_v"), "supply", 0)
    reference = claim_value("iac", DUTY_REFERENCE)
    if supply != reference["supply_v"] or record.get("external_bench_reference_only") is not True:
        return result("NOT_TESTED", reason="BENCH_CONTEXT_MISMATCH")
    if record.get("duty_convention_matches_reference") is not True:
        return result(
            "REFERENCE_ONLY", reason="DUTY_CONVENTION_UNVERIFIED", reported_landmarks=reference,
            reported_region=None, actual_opening_pct=None, actual_airflow=None,
            source_ids=[DUTY_REFERENCE], duty_definition_verified=False,
        )

    observation = None
    region = None
    for name in ("emergency", "closing", "closed"):
        lower, upper = reference[name]
        if lower <= duty <= upper:
            region = name.upper() + "_REGION"
    for name in ("reopens", "emergency_equivalent", "half_open", "full_open"):
        if duty == reference[name]:
            observation = name
            region = "REOPENING_REGION" if name == "reopens" else "OPENING_REGION"
    return result(
        "REFERENCE_ONLY", reported_region=region, reported_observation=observation,
        actual_opening_pct=None, actual_airflow=None, source_ids=[DUTY_REFERENCE],
        part_attribution_reported=True, not_oem_duty_map=True, duty_definition_verified=False,
        caller_declares_matching_duty_convention=True,
    )


def iac_rl_reference(record):
    """Calculate a linear R/L scenario from caller-supplied model parameters."""
    resistance = require_number(record.get("resistance_ohm"), "assumed resistance", 1e-6, 1e6)
    inductance = require_number(record.get("assumed_inductance_h"), "assumed inductance", 1e-9, 1e3)
    voltage = require_number(record.get("applied_v"), "assumed voltage", 0)
    elapsed = require_number(record.get("elapsed_us"), "elapsed time", 0) / 1e6
    current = (voltage / resistance) * -math.expm1(-elapsed * resistance / inductance)
    return result(
        "SIMULATED", assumed_r_ohm=resistance, assumed_l_h=inductance, modeled_current_a=current,
        modeled_stored_energy_j=0.5 * inductance * current ** 2, assumes_fixed_linear_RL=True,
        actual_inductance_h=None, clamp_rating_v=None,
    )


_RELAY_KEYS = ("rsr_input_supply_ok", "lh21_system_command_ok", "rsr_output_ok")
_FAULT_OBSERVATIONS = {
    "supply_ok", "ground_ok", "command_present", "current_response_ok", "mechanical_response_ok",
    "idle_conditions_ok", *_RELAY_KEYS,
}
_FAULT_GATES = ("independent_measurements_verified", "common_timebase", "history_complete")
_RELAY_GATE = "relay_context_independently_verified"


def iac_fault_candidates(record):
    """Classify caller-checked measurements sharing an uninterrupted time window."""
    if not isinstance(record, dict) or record.keys() - _FAULT_OBSERVATIONS - {*_FAULT_GATES, _RELAY_GATE}:
        raise ValueError("unknown IAC observations")
    if any(record.get(key) is not None and type(record[key]) is not bool for key in _FAULT_OBSERVATIONS):
        raise ValueError("IAC observations must be bool or null")
    unverified = [key for key in _FAULT_GATES if record.get(key) is not True]
    if unverified:
        return result("NOT_TESTED", candidates=[], issues=unverified)

    relay_verified = record.get(_RELAY_GATE) is True
    relay_context = {key: record.get(key) if relay_verified else None for key in _RELAY_KEYS}
    supply, ground = record.get("supply_ok"), record.get("ground_ok")
    command, current = record.get("command_present"), record.get("current_response_ok")
    idle = record.get("idle_conditions_ok")
    candidates = []
    if supply is False:
        input_supply, relay_command, output = (relay_context[key] for key in _RELAY_KEYS)
        if output is True:
            candidates.append("IAC_FEED_FROM_RELAY_OUTPUT")
        elif output is False and input_supply is True and relay_command is True:
            candidates.append("RSR_OUTPUT_PATH")
        elif output is False and (input_supply is False or relay_command is False):
            candidates.append("RSR_SUPPLY_OR_COMMAND_PATH")
        else:
            candidates.append("SUPPLY_RELAY_CONNECTOR_OR_WIRING")
    if supply is True and ground is True:
        if command is False and idle is True:
            candidates.append("CONTROL_OUTPUT_OR_CONTROL_WIRE")
        if command is True and current is False:
            candidates.append("COIL_CONNECTOR_DRIVER_OR_WIRING")
        if command is True and current is True and record.get("mechanical_response_ok") is False and idle is True:
            candidates.append("VALVE_MOVEMENT_OR_AIR_PATH")
    return result(
        "SUSPECTED" if candidates else "INCONCLUSIVE", candidates=candidates,
        relay_context=relay_context, relay_context_independently_verified=relay_verified,
        source_ids=[SUPPLY_PATH, CURRENT_REFERENCE],
    )


def _vst_observation(capture):
    rows, issues = qualified_samples(capture, ("lh33_v",))
    reference = claim_value("iac", VST_REFERENCE)
    threshold, window_us = reference["low_pulse_v"], reference["window_ms"] * 1000
    duration = rows[-1]["t_us"] - rows[0]["t_us"] if len(rows) >= 2 else 0
    below = sum(row["lh33_v"] < threshold for row in rows) if not issues else None
    return {
        "kind": "VST_reference", "duration_us": duration,
        "observed_samples_below_2_5v": below, "reference_voltage_v": threshold,
        "reference_window_us": window_us, "sample_count": len(rows),
        "status": "NOT_TESTED" if issues or duration < window_us else "REFERENCE_ONLY",
        "reference_condition_conflict": True,  # TP32134/1 TR and the R9 summary differ on pulse state.
        "vst_equivalence_verified": False, "pulse_absence_verified": False, "issues": list(issues),
        "source_ids": [VST_REFERENCE],
    }


def iac_checks(record):
    if normalize_part(record.get("part")) != PART:
        return result("NOT_TESTED", reason="PART_MISMATCH")
    checks = []
    out = result(checks=checks, inductance_h=None, clamp_rating_v=None)
    if "resistance_ohm" in record:
        resistance = require_number(record["resistance_ohm"], "resistance", 0)
        checks.append({
            "kind": "coil_resistance", "status": "REFERENCE_ONLY" if record.get("isolated") is True else "NOT_TESTED",
            "nominal_ohm": claim_value("iac", COIL_REFERENCE), "observed_ohm": resistance,
            "tolerance_ohm": None, "source_ids": [COIL_REFERENCE],
        })
    if "idle_dmm_v" in record:
        voltage = require_number(record["idle_dmm_v"], "idle DMM voltage", 0)
        conditions = all(record.get(key) is True for key in ("warm_idle", "meter_verified", "conditions_verified"))
        status = "NOT_TESTED"
        if conditions and record.get("reference_point") == "LH33_to_LH5" and "voltage_uncertainty_v" in record:
            status = bounds(voltage, record["voltage_uncertainty_v"], *claim_value("iac", DMM_REFERENCE)["idle_v"])
        checks.append({
            "kind": "historical_idle_meter", "status": status, "observed_v": voltage,
            "not_pwm_amplitude": True, "source_ids": [DMM_REFERENCE],
        })
    if "current_a" in record:
        checks.append({
            "kind": "historical_DTC223_current", "observed_a": require_number(record["current_a"], "current", 0),
            "reference_a": claim_value("iac", CURRENT_REFERENCE)["threshold"], "status": "REFERENCE_ONLY",
            "actual_dtc_predicted": False, "current_statistic_verified": False, "source_ids": [CURRENT_REFERENCE],
        })
    if "vst_capture" in record:
        checks.append(_vst_observation(record["vst_capture"]))
    if "pwm_capture" in record:
        out["pwm"] = pwm_capture(record["pwm_capture"])
    if "opening_reference" in record:
        if not isinstance(record["opening_reference"], dict):
            raise ValueError("opening_reference must be an object")
        out["opening_reference"] = iac_opening_reference({**record["opening_reference"], "part": record["part"]})
    if "supply_v" in record:
        voltage = require_number(record["supply_v"], "supply", 0)
        out.update(
            ideal_dc_current_a=voltage / claim_value("iac", COIL_REFERENCE), ideal_dc_is_not_pwm_or_rating=True,
            ideal_dc_source_ids=[COIL_REFERENCE],
        )
    if "rl_model" in record:
        out["rl_model"] = iac_rl_reference(record["rl_model"])
    if "observations" in record:
        out["fault_candidates"] = iac_fault_candidates(record["observations"])
    return out


def fan_event(rec):
    """Compare observations around one independently observed fan activation."""
    channels = ("iac_supply_v", "rpm", "fan_on", "iac_duty_pct")
    rows, issues = qualified_samples(rec, channels)
    issues = list(issues)
    if rec.get("fan_state_independently_verified") is not True:
        issues.append("FAN_STATE_UNVERIFIED")
    if issues:
        return result("NOT_TESTED", issues=issues)
    states = [row["fan_on"] for row in rows]
    if any(state not in (0, 1) for state in states) or any(
        row["rpm"] < 0 or not 0 <= row["iac_duty_pct"] <= 100 for row in rows
    ):
        raise ValueError("invalid fan observation")
    edges = [i for i in range(1, len(states)) if states[i - 1] != states[i]]
    if states[0] != 0 or len(edges) != 1:
        return result("NOT_TESTED", reason="SINGLE_FAN_ON_EVENT_REQUIRED")

    edge = edges[0]
    before, after = rows[:edge], rows[edge:]
    if min(len(before), len(after)) < 3:
        return result("NOT_TESTED", reason="BASELINE_OR_POST_TOO_SHORT")
    baseline_supply = median(row["iac_supply_v"] for row in before)
    baseline_rpm = median(row["rpm"] for row in before)
    return result(
        "OBSERVED_CORRELATION_ONLY", fan_event_t_us=after[0]["t_us"],
        fan_event_interval_us=[before[-1]["t_us"], after[0]["t_us"]],
        supply_drop_v=max(0, baseline_supply - min(row["iac_supply_v"] for row in after)),
        rpm_drop=max(0, baseline_rpm - min(row["rpm"] for row in after)),
        baseline_sample_count=len(before), post_sample_count=len(after),
        source_ids=[FAN_REFERENCE], causality_verified=False,
    )
