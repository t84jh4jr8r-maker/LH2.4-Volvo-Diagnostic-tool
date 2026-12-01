"""Summarize recorded EZK crank sensor voltages relative to terminal 20."""

from math import fsum, isfinite, sqrt


def _voltage(value):
    if value is None:
        return None
    if type(value) not in (int, float):
        raise ValueError("CPS voltages must be numbers or null")
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if isfinite(value) else None


def _ac_rms(intervals, duration):
    if not duration:
        return None

    low = min(min(left, right) for _, left, right in intervals)
    span = max(max(left, right) for _, left, right in intervals) - low
    if span == 0:
        return 0.0

    # Center and scale before integrating so a DC offset cannot cancel the variance.
    normalized = [
        (dt / duration, (left - low) / span, (right - low) / span)
        for dt, left, right in intervals
    ]
    mean = fsum(weight * (left + right) / 2 for weight, left, right in normalized)
    variance = fsum(
        weight * (((left + right) / 2 - mean) ** 2 + (right - left) ** 2 / 12)
        for weight, left, right in normalized
    )
    return span * sqrt(variance)


def audit_capture(capture):
    """Compute observed amplitudes and integrate consecutive valid samples only."""
    if not isinstance(capture, dict) or not isinstance(capture.get("samples"), list):
        raise ValueError("cps_capture must be an object with a samples array")
    interval_limit = capture.get("max_interval_us")
    if type(interval_limit) is not int or interval_limit <= 0:
        raise ValueError("cps_capture.max_interval_us must be a positive integer")

    rows = []
    usable = []
    for sample in capture["samples"]:
        if not isinstance(sample, dict) or not {"t_us", "v10", "v23"} <= sample.keys():
            raise ValueError("CPS samples must contain t_us, v10 and v23")
        timestamp = sample["t_us"]
        if type(timestamp) is not int or timestamp < 0 or (rows and timestamp <= rows[-1][0]):
            raise ValueError("CPS timestamps must be strictly increasing non-negative integers")
        valid = sample.get("valid", True)
        clipped = sample.get("clipped", False)
        if type(valid) is not bool or type(clipped) is not bool:
            raise ValueError("CPS valid and clipped flags must be booleans")
        v10, v23 = _voltage(sample["v10"]), _voltage(sample["v23"])
        if valid and not clipped and v10 is not None and v23 is not None and isfinite(v23 - v10):
            differential = v23 - v10
            usable.append((v10, v23, differential, v10 / 2 + v23 / 2))
        else:
            differential = None
        rows.append((timestamp, differential))

    intervals = []
    for (start, left), (end, right) in zip(rows, rows[1:]):
        dt = end - start
        if left is not None and right is not None and dt <= interval_limit:
            intervals.append((dt, left, right))
    duration = sum(dt for dt, _, _ in intervals)
    gaps = max(0, len(rows) - 1) - len(intervals)

    missing_checks = [
        key for key in ("calibration_verified", "simultaneous_verified", "reference_verified",
                        "capture_integrity_verified")
        if capture.get(key) is not True
    ]
    invalid = len(rows) - len(usable)
    qualified = len(rows) >= 2 and not invalid and not gaps and not missing_checks
    pin10, pin23, diff, common = zip(*usable) if usable else ((), (), (), ())
    diff_min = min(diff, default=None)
    diff_max = max(diff, default=None)
    vpp = diff_max - diff_min if usable else None
    if vpp is not None and not isfinite(vpp):
        raise ValueError("CPS differential voltage span is out of range")

    return {
        "status": "QUALIFIED_CAPTURE_ONLY" if qualified else "UNQUALIFIED_CAPTURE",
        "sample_start_us": rows[0][0] if rows else None,
        "sample_end_us": rows[-1][0] if rows else None,
        "n": len(rows),
        "invalid_or_clipped": invalid,
        "gap_intervals": gaps,
        "unverified_checks": missing_checks,
        "integrated_duration_us": duration,
        "observed_diff_min_v": diff_min,
        "observed_diff_max_v": diff_max,
        "observed_diff_vpp": vpp,
        "observed_cm_min_v": min(common, default=None),
        "observed_cm_max_v": max(common, default=None),
        "observed_pin10_min_v": min(pin10, default=None),
        "observed_pin10_max_v": max(pin10, default=None),
        "observed_pin23_min_v": min(pin23, default=None),
        "observed_pin23_max_v": max(pin23, default=None),
        "calculated_diff_ac_rms_v": _ac_rms(intervals, duration),
        "oem_meter_equivalence_verified": False,
        "sensor_max_rating_v": None,
        "common_mode_rating_v": None,
        "vehicle_connection_approved": False,
    }
