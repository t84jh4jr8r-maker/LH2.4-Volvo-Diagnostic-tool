"""Offline sampled CPS crossings and Bosch 124 input trigger observations."""

from component_observation import (
    normalize_part,
    qualified_samples,
    require_number,
    result,
    transitions,
)


def _sampled_edges(rows, channel, low, high):
    previous_time = {current["t_us"]: previous["t_us"] for previous, current in zip(rows, rows[1:])}
    return [
        (previous_time[observed], observed, state)
        for observed, state in transitions(rows, channel, low, high)
    ]


def cps_polarity(record):
    """Observe both lead-order conventions on the same qualified recording."""
    rows, issues = qualified_samples(record, ["v10", "v23"])
    out = result(
        "NOT_TESTED",
        issues=issues,
        legacy_definition="V23-V10",
        candidate_sensor_definition="V10-V23",
        physical_polarity_verified=False,
        phase_deg=None,
        crossing_time_definition="hysteresis threshold sample, not exact zero",
        interpolated_crossings=False,
        possible_unobserved_transitions=True,
        source_ids=["PAPER", "WIRING94"],
    )
    if issues:
        return out

    hysteresis = require_number(record.get("hysteresis_v"), "hysteresis", minimum=0)
    if hysteresis == 0:
        raise ValueError("hysteresis must be positive")
    candidate = [
        {"t_us": row["t_us"], "differential_v": row["v10"] - row["v23"]}
        for row in rows
    ]
    low = min(row["differential_v"] for row in candidate)
    high = max(row["differential_v"] for row in candidate)
    edges = _sampled_edges(candidate, "differential_v", -hysteresis, hysteresis)
    out.update(
        status="QUALIFIED_CAPTURE_ONLY",
        candidate_min_v=low,
        candidate_max_v=high,
        legacy_min_v=-high,
        legacy_max_v=-low,
        vpp=high - low,
        hysteresis_v=hysteresis,
        candidate_rising_crossing_count=sum(state == 1 for _, _, state in edges),
        candidate_falling_crossing_count=sum(state == 0 for _, _, state in edges),
        legacy_rising_crossing_count=sum(state == 0 for _, _, state in edges),
        legacy_falling_crossing_count=sum(state == 1 for _, _, state in edges),
        candidate_crossings=[
            {"candidate_direction": "rising" if state else "falling",
             "observed_us": observed, "sample_bracket_us": [previous, observed]}
            for previous, observed, state in edges
        ],
    )
    return out


def ignition_reference(record):
    """Report trigger-input samples for a caller-identified Bosch 124 module."""
    if not isinstance(record, dict):
        raise ValueError("capture must be an object")
    out = result(
        "NOT_TESTED",
        spark_confirmed=False,
        clamp_rating_v=None,
        high_width_is_verified_dwell=False,
        possible_unobserved_transitions=True,
        source_ids=["WIRING94", "PS_CATALOG"],
    )
    if normalize_part(record.get("part")) != "0227100124":
        out["reason"] = "124_ONLY_NO_145_SUBSTITUTION"
        return out

    rows, issues = qualified_samples(record, ["trigger_v"])
    out["issues"] = issues
    if issues:
        return out

    low = require_number(record.get("low_v"), "low trigger threshold")
    high = require_number(record.get("high_v"), "high trigger threshold")
    if low >= high:
        raise ValueError("trigger hysteresis thresholds must be ordered")
    edges = _sampled_edges(rows, "trigger_v", low, high)
    falls = [(previous, observed) for previous, observed, state in edges if state == 0]
    complete_highs = [
        end - start
        for (_, start, state), (_, end, next_state) in zip(edges, edges[1:])
        if state == 1 and next_state == 0
    ]
    out.update(
        status="QUALIFIED_CAPTURE_ONLY",
        observed_trigger_min_v=min(row["trigger_v"] for row in rows),
        observed_trigger_max_v=max(row["trigger_v"] for row in rows),
        trigger_thresholds_v=[low, high],
        falling_edge_t_us=[observed for _, observed in falls],
        falling_edge_sample_bounds_us=[list(pair) for pair in falls],
        observed_high_pulse_width_us=complete_highs,
        pulse_width_definition="difference between recorded rise and fall sample timestamps",
    )
    return out
