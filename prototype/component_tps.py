"""Compare saved TPS idle voltages using the historical VST running-test reference."""

from decimal import Decimal

from component_observation import claim_value, num, result


TPS_POINTS = "tps_recorded_voltage_points"
TPS_VST_REFERENCE = "tps_historical_vst_idle_boundary"
REFERENCE_STATES = {"BELOW_REFERENCE", "ABOVE_REFERENCE"}


def _observation(reading, point, boundary, common_issues):
    if not isinstance(reading, dict):
        raise ValueError("TPS channel must be an object")
    issues = list(common_issues)
    reference = point["reference_point"]
    if reading.get("reference_point") != reference or reading.get("reference_verified") is not True:
        issues.append("REFERENCE_UNVERIFIED")
    if reading.get("calibration_verified") is not True:
        issues.append("CALIBRATION_UNVERIFIED")
    if reading.get("valid", True) is not True or reading.get("clipped", False) is not False:
        issues.append("INVALID_OR_CLIPPED_SAMPLE")

    voltage = reading.get("voltage_v")
    uncertainty = reading.get("uncertainty_v")
    if not num(voltage) or (boundary is not None and voltage < 0):
        issues.append("VOLTAGE_MISSING_OR_INVALID")
    if not num(uncertainty) or uncertainty < 0:
        issues.append("UNCERTAINTY_MISSING_OR_INVALID")

    state = "NOT_TESTED"
    if not issues:
        state = "RAW_ONLY"
        if boundary is not None:
            value, error = Decimal(str(voltage)), Decimal(str(uncertainty))
            if value + error < boundary:
                state = "BELOW_REFERENCE"
            elif value - error > boundary:
                state = "ABOVE_REFERENCE"
            else:
                state = "INDETERMINATE"
    return {
        "status": state, "issues": issues, "signal_pin": point["signal_pin"],
        "reference_candidate": reference,
        "voltage_v": None if issues else voltage, "uncertainty_v": None if issues else uncertainty,
    }


def tps_snapshot(record):
    """Review one powered snapshot; require synchronization only for the shared-net comparison."""
    if not isinstance(record, dict):
        raise ValueError("TPS snapshot must be an object")
    points = claim_value("tps", TPS_POINTS)
    readings = record.get("channels")
    if not isinstance(readings, dict) or readings.keys() - points.keys():
        raise ValueError("TPS channels must be an object with lh, ezk or wot_lh readings")

    common_issues = []
    if record.get("powered") is not True:
        common_issues.append("POWERED_STATE_UNVERIFIED")
    if record.get("capture_integrity_verified") is not True:
        common_issues.append("CAPTURE_INTEGRITY_UNVERIFIED")
    historical_boundary = claim_value("tps", TPS_VST_REFERENCE)
    boundary = Decimal(str(historical_boundary))
    observations = {
        channel: _observation(
            reading, points[channel], boundary if channel != "wot_lh" else None, common_issues,
        )
        for channel, reading in readings.items()
    }

    comparison_issues = []
    if record.get("simultaneous_verified") is not True:
        comparison_issues.append("SYNCHRONIZATION_UNVERIFIED")
    idle_states = [observations.get(channel, {}).get("status") for channel in ("lh", "ezk")]
    if any(state not in REFERENCE_STATES for state in idle_states):
        comparison_issues.append("IDLE_READINGS_NOT_COMPARABLE")
    comparison = "NOT_EVALUABLE"
    if not comparison_issues:
        comparison = "AGREE" if idle_states[0] == idle_states[1] else "MISMATCH_CANDIDATE"

    has_observation = any(row["status"] != "NOT_TESTED" for row in observations.values())
    status = "REFERENCE_ONLY" if has_observation else "NOT_TESTED"
    return result(status, channels=observations, comparison=comparison, comparison_issues=comparison_issues,
                  historical_vst_boundary_v=historical_boundary, absolute_target_threshold_enabled=False,
                  wot_missing_fault_enabled=False, dtc_213_missing_fault_enabled=False,
                  dtm2_333_missing_fault_enabled=False, source_ids=[TPS_POINTS, TPS_VST_REFERENCE])
