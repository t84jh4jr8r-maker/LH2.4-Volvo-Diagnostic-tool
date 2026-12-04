"""Review saved TPS readings against the historical VST running-test reference."""

from decimal import Decimal

from component_observation import claim_value, num, result


TPS_POINTS = "tps_recorded_voltage_points"
TPS_VST_REFERENCE = "tps_historical_vst_idle_boundary"
TPS_EA_ENTRY = "tps_historical_vst_ea_entry"
TPS_EB3_METER = "tps_historical_eb3_key_on_meter"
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


def _timestamp(value):
    return value if type(value) is int and value >= 0 else None


def _running_test_entry(entry, point, boundary, common_issues):
    """Evaluate EA only for a qualified LH reading aligned to the recorded entry."""
    issues = list(common_issues)
    if not isinstance(entry, dict):
        issues.append("ENTRY_RECORD_MISSING_OR_INVALID")
        entry = {}
    entry_time = _timestamp(entry.get("timestamp_us"))
    if entry.get("entry_verified") is not True or entry_time is None:
        issues.append("RUNNING_TEST_ENTRY_UNVERIFIED")
    if entry.get("alignment_verified") is not True:
        issues.append("ENTRY_ALIGNMENT_UNVERIFIED")

    reading = entry.get("lh")
    observation = None
    if not isinstance(reading, dict):
        issues.append("ENTRY_LH_READING_MISSING_OR_INVALID")
    else:
        sample_time = _timestamp(reading.get("timestamp_us"))
        if sample_time is None:
            issues.append("ENTRY_SAMPLE_TIME_UNVERIFIED")
        elif entry_time is not None and sample_time != entry_time:
            issues.append("ENTRY_SAMPLE_TIME_MISMATCH")
        observation = _observation(reading, point, boundary, issues)
        issues = observation["issues"]

    status = "NOT_EVALUABLE"
    if observation is not None:
        state = observation["status"]
        if state == "ABOVE_REFERENCE":
            status = "CONDITION_MET"
        elif state == "BELOW_REFERENCE":
            status = "CONDITION_NOT_MET"
        elif state == "INDETERMINATE":
            issues = [*issues, "VOLTAGE_INTERVAL_TOUCHES_OR_SPANS_REFERENCE"]
    return {
        "status": status, "issues": issues, "timestamp_us": entry_time,
        "lh": observation, "source_id": TPS_EA_ENTRY,
    }


def tps_snapshot(record):
    """Review an EB snapshot and, when provided, the independent EA entry reading."""
    if not isinstance(record, dict):
        raise ValueError("TPS snapshot must be an object")
    points = claim_value("tps", TPS_POINTS)
    has_entry = "running_test_entry" in record
    readings = record.get("channels", {} if has_entry else None)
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

    source_ids = [TPS_POINTS, TPS_VST_REFERENCE, TPS_EB3_METER]
    details = {
        "eb3_service_reference": {
            **claim_value("tps", TPS_EB3_METER),
            "approximate": True, "historical_only": True,
            "target_applicability": "UNVERIFIED", "source_id": TPS_EB3_METER,
        },
    }
    qualified = list(observations.values())
    if has_entry:
        entry = _running_test_entry(record["running_test_entry"], points["lh"], boundary, common_issues)
        details["running_test_entry"] = entry
        source_ids.append(TPS_EA_ENTRY)
        if entry["lh"] is not None:
            qualified.append(entry["lh"])
    has_observation = any(row["status"] != "NOT_TESTED" for row in qualified)
    status = "REFERENCE_ONLY" if has_observation else "NOT_TESTED"
    return result(status, channels=observations, comparison=comparison, comparison_issues=comparison_issues,
                  historical_vst_boundary_v=historical_boundary, absolute_target_threshold_enabled=False,
                  wot_missing_fault_enabled=False, dtc_213_missing_fault_enabled=False,
                  dtm2_333_missing_fault_enabled=False, source_ids=source_ids, **details)
