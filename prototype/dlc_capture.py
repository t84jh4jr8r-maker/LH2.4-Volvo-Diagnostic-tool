"""Preserve and review offline A6 LED samples with independent ignition context."""

from itertools import groupby

from capture_replay import replay
from manual_extended import FLASH_TIMING_FIELDS, decode_flash_code


DISTURBANCE_REFERENCE = "vst_ez116k_diagnostic_disturbance"


def _ignition_epochs(samples):
    """Use sample bounds, without assigning an exact ignition-switch edge time."""
    timeline = []
    shutdowns = []
    key_off_activity = False
    for on, grouped in groupby(samples, key=lambda sample: sample["values"]["ignition_on"]):
        rows = list(grouped)
        first, last = rows[0]["timestamp_us"], rows[-1]["timestamp_us"]
        if not on:
            active_times = [sample["timestamp_us"] for sample in rows if sample["values"]["dlc_active"]]
            key_off_activity |= bool(active_times)
            if timeline:
                shutdowns.append({
                    "key_off_between_us": [timeline[-1]["last_sample_us"], first],
                    "active_sample_count": len(active_times),
                    "active_sample_span_us": [active_times[0], active_times[-1]] if active_times else None,
                })
        timeline.append({"ignition_on": on, "first_sample_us": first, "last_sample_us": last})
    return timeline, shutdowns, key_off_activity


def analyze_diagnostic_capture(record):
    """Gate frame extraction on a qualified key-ON DTM1 response window."""
    if not isinstance(record, dict):
        raise ValueError("diagnostic_capture must be an object")
    window = replay(record.get("capture"), trigger_us=record.get("trigger_us"),
                    pre_us=record.get("pre_us"), post_us=record.get("post_us"))
    raw = window["raw"]
    samples = raw["samples"]
    issues = [*window["source_issues"], *raw["issues"]]
    socket = record.get("socket")
    if socket != "A6":
        issues.append("A6_SOCKET_REQUIRED")
    if raw["max_gap_us"] is None:
        issues.append("SAMPLE_GAP_LIMIT_UNDECLARED")
    if len(samples) < 2:
        issues.append("INSUFFICIENT_SAMPLES")
    for flag, issue in (("ignition_state_verified", "IGNITION_STATE_UNVERIFIED"),
                        ("signal_verified", "LED_SIGNAL_UNVERIFIED")):
        if record.get(flag) is not True:
            issues.append(issue)
    if any(type(sample["values"].get(signal)) is not bool for signal in ("dlc_active", "ignition_on")
           for sample in samples):
        issues.append("MISSING_OR_INVALID_LED_OR_IGNITION_STATE")

    report = {
        "status": "NOT_TESTED", "code": None, "issues": issues,
        "socket": socket if isinstance(socket, str) else None,
        "window_us": window["window_us"], "raw": raw,
        "capture_evidence": window["evidence"], "target_applicability": "UNVERIFIED",
        "ignition_timeline": [], "shutdown_transients": [],
        "disturbance_reference_id": DISTURBANCE_REFERENCE,
        "electrical_limits_verified": False, "active_transmission_enabled": False,
        "timing_verified_on_vehicle": False, "vehicle_connection_approved": False,
        "cause_confirmed": False,
    }
    if issues:
        return report

    timeline, shutdowns, key_off_activity = _ignition_epochs(samples)
    report.update(ignition_timeline=timeline, shutdown_transients=shutdowns)
    if any(not epoch["ignition_on"] for epoch in timeline):
        report["status"] = "KEY_OFF_ACTIVITY" if key_off_activity else "KEY_OFF_WINDOW"
        return report

    mode = record.get("mode")
    if type(mode) is not int or mode != 1 or record.get("response_window_verified") is not True:
        issues.append("DTM1_RESPONSE_WINDOW_UNVERIFIED")
        return report
    timing = record.get("timing")
    if not isinstance(timing, dict) or timing.keys() != FLASH_TIMING_FIELDS:
        issues.append("FLASH_TIMING_BOUNDS_REQUIRED")
        return report

    edges = [[current["timestamp_us"], int(current["values"]["dlc_active"])]
             for previous, current in zip(samples, samples[1:])
             if previous["values"]["dlc_active"] != current["values"]["dlc_active"]]
    # An active end sample may be a clipped response boundary rather than a complete digit.
    complete = not (samples[0]["values"]["dlc_active"] or samples[-1]["values"]["dlc_active"])
    code = decode_flash_code(edges, continuity=True, complete=complete,
                             interval_uncertainty_us=raw["max_gap_us"], **timing)
    report.update(status="FRAME_CANDIDATE" if code is not None else "INVALID_FRAME", code=code)
    if code is None:
        issues.append("NO_COMPLETE_THREE_DIGIT_FRAME")
    return report
