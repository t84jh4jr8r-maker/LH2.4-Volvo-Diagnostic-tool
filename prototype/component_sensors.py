"""Offline observations for ECT resistance, ECT voltage, and known-flow MAF readings."""

from math import exp

from component_observation import bounds, claim_value, normalize_part, num, require_number, result
from capture_replay import replay


ECT_MODEL_CLAIM = "ect_r9_ect_model"
ECT_RANGE_REFERENCES = (
    ("LH_MANUAL", "ect_r9_ect_volvo_r", "Historical Volvo 240 component specifications"),
    ("SAAB_ECT", "ect_r9_ect_saab_r", "Saab 9000 TCS component cross-reference"),
)
ECT_VOLTAGE_REFERENCE = "ect_ecu_voltage_reference_points"
ECT_WIRING_REFERENCE = "wiring_1994_dual_ect_routes"
MAF_BENCH_CLAIM = "amm_bosch_60_kg_h_bench_example"


def ect_reference(record):
    """Compare two independently measured resistance legs at exact reference temperatures."""
    if not isinstance(record, dict):
        raise ValueError("ECT record must be an object")
    if normalize_part(record.get("part")) != "0280130032":
        return result("NOT_TESTED", reason="PART_MISMATCH", comparisons=[])
    if record.get("temp_c") is None:
        return result("NOT_TESTED", reason="TEMPERATURE_UNVERIFIED", comparisons=[])
    temperature = require_number(record["temp_c"], "temp_c", -50, 150)
    model = claim_value("ect", ECT_MODEL_CLAIM)
    nominal = model["r25_ohm"] * exp(
        model["beta_k"] * (1 / (temperature + 273.15) - 1 / 298.15)
    )
    report = result(
        nominal_model_ohm=nominal,
        model_status="CALCULATED",
        model_claim_id=ECT_MODEL_CLAIM,
        temperature_model_is_diagnostic_threshold=False,
        source_ids=["PAPER", "SAAB_ECT", "LH_MANUAL"],
        comparisons=[],
    )
    if not all(record.get(field) is True for field in
               ("isolated", "temperature_equilibrated", "instrument_verified")):
        report.update(status="NOT_TESTED", reason="RESISTANCE_MEASUREMENT_CONDITIONS_UNVERIFIED")
        return report
    if record.get("reference_point") != "each_pin_to_housing":
        report.update(status="NOT_TESTED", reason="WRONG_REFERENCE_POINT")
        return report
    if record.get("uncertainty_ohm") is None or record.get("temperature_uncertainty_c") is None:
        report.update(status="NOT_TESTED", reason="MEASUREMENT_UNCERTAINTY_UNVERIFIED")
        return report

    uncertainty = require_number(record["uncertainty_ohm"], "uncertainty_ohm", 0)
    temperature_uncertainty = require_number(
        record["temperature_uncertainty_c"], "temperature_uncertainty_c", 0
    )
    legs = record.get("legs_ohm")
    if not isinstance(legs, dict) or not legs or legs.keys() - {"lh", "ezk"}:
        raise ValueError("legs_ohm must contain lh, ezk, or both")
    readings = {name: require_number(value, f"{name} resistance", 0)
                for name, value in legs.items()}

    # Each table is evaluated independently at its own documented points.
    if temperature_uncertainty == 0 and temperature.is_integer():
        for source, claim, scope in ECT_RANGE_REFERENCES:
            interval = claim_value("ect", claim).get(str(int(temperature)))
            if interval is None:
                continue
            for leg, reading in readings.items():
                report["comparisons"].append({
                    "leg": leg,
                    "source": source,
                    "claim_id": claim,
                    "source_scope": scope,
                    "range_ohm": list(interval),
                    "status": bounds(reading, uncertainty, *interval),
                })
    if len(readings) == 2:
        report["observed_leg_difference_ohm"] = abs(readings["lh"] - readings["ezk"])
        report["leg_difference_threshold_ohm"] = None
    if not report["comparisons"]:
        report["reason"] = "NO_EXACT_DOCUMENTED_TEMPERATURE_CONDITION"
    return report


def ect_capture(record):
    """Summarize saved connected-sensor voltages at their respective references."""
    if not isinstance(record, dict):
        raise ValueError("ECT capture must be an object")
    references = claim_value("ect", ECT_VOLTAGE_REFERENCE)
    channels = record.get("channels")
    if not isinstance(channels, dict) or not channels or channels.keys() - references.keys():
        raise ValueError("ECT capture channels must contain lh, ezk, or both")

    window = replay(record.get("capture"), trigger_us=record.get("trigger_us"),
                    pre_us=record.get("pre_us"), post_us=record.get("post_us"))
    raw = window["raw"]
    # Check missing or null readings per channel. A sample flagged invalid affects both.
    common_issues = window["source_issues"] + [
        issue for issue in raw["issues"] if issue not in {"MISSING_CHANNELS", "INVALID_SAMPLE"}
    ]
    if any(sample.get("valid") is False for sample in raw["samples"]):
        common_issues.append("INVALID_SAMPLE")
    if raw["max_gap_us"] is None:
        common_issues.append("SAMPLE_GAP_LIMIT_UNDECLARED")
    if len(raw["samples"]) < 2:
        common_issues.append("INSUFFICIENT_SAMPLES")
    if record.get("sensor_connected") is not True:
        common_issues.append("CONNECTED_SENSOR_UNVERIFIED")

    routes = claim_value("wiring_1994", ECT_WIRING_REFERENCE)
    observations = {}
    for channel, metadata in channels.items():
        if not isinstance(metadata, dict):
            raise ValueError("ECT channel metadata must be an object")
        reference = references[channel]
        expected_reference = reference["reference_point"]
        sensor_terminal = reference["sensor_terminal"]
        recorded_reference = metadata.get("reference_point")
        if recorded_reference is not None and not isinstance(recorded_reference, str):
            raise ValueError("ECT reference point must be text")
        issues = list(common_issues)
        if recorded_reference != expected_reference or metadata.get("reference_verified") is not True:
            issues.append("REFERENCE_UNVERIFIED")
        if metadata.get("calibration_verified") is not True:
            issues.append("CALIBRATION_UNVERIFIED")
        uncertainty = metadata.get("uncertainty_v")
        if uncertainty is None:
            issues.append("VOLTAGE_UNCERTAINTY_UNVERIFIED")
        else:
            uncertainty = require_number(uncertainty, "ECT voltage uncertainty", 0)

        values = [sample["values"].get(f"ect_{channel}_v") for sample in raw["samples"]]
        if any(not num(value) for value in values):
            issues.append("VOLTAGE_SAMPLES_MISSING_OR_INVALID")
        observations[channel] = {
            "status": "NOT_TESTED" if issues else "OBSERVED",
            "issues": sorted(set(issues)),
            "signal_pin": routes[f"sensor_terminal_{sensor_terminal}"]["destination"],
            "reference_candidate": expected_reference,
            "reference_recorded": recorded_reference,
            "voltage_summary_v": None if issues else {
                "sample_count": len(values), "first": values[0], "last": values[-1],
                "min": min(values), "max": max(values), "uncertainty": uncertainty,
            },
        }

    observed = sum(row["status"] == "OBSERVED" for row in observations.values())
    status = "NOT_TESTED"
    if observed:
        status = "OBSERVED" if observed == len(observations) else "PARTIAL"
    return result(status, channels=observations, window_us=window["window_us"],
                  capture_evidence=window["evidence"], temperature_c=None,
                  source_ids=[ECT_WIRING_REFERENCE, ECT_VOLTAGE_REFERENCE])


def maf_reference(record):
    """Evaluate a single Bosch reference point when the flow is known independently."""
    if not isinstance(record, dict):
        raise ValueError("MAF record must be an object")
    if normalize_part(record.get("part")) not in ("0280212016", "0280212021"):
        return result("NOT_TESTED", reason="PART_MISMATCH", flow_inferred=False)

    flow = record.get("flow_kg_h")
    flow_uncertainty = record.get("flow_uncertainty_kg_h")
    if (record.get("independent_flow_verified") is not True
            or record.get("conditions_verified") is not True
            or not num(flow) or flow != 60
            or not num(flow_uncertainty) or flow_uncertainty != 0):
        return result("NOT_TESTED", reason="EXACT_REFERENCE_FLOW_NOT_ESTABLISHED", flow_inferred=False)
    band = record.get("service_band")
    if band not in ("new", "up_to_160000km"):
        return result("NOT_TESTED", reason="SERVICE_BAND_UNKNOWN", flow_inferred=False)
    if record.get("voltage_v") is None or record.get("uncertainty_v") is None:
        return result("NOT_TESTED", reason="MEASUREMENT_UNCERTAINTY_UNVERIFIED", flow_inferred=False)

    reference = claim_value("amm", MAF_BENCH_CLAIM)
    prefix = "new" if band == "new" else "service"
    interval = [reference[f"{prefix}_min"], reference[f"{prefix}_max"]]
    return result(
        comparison=bounds(record["voltage_v"], record["uncertainty_v"], *interval),
        reference_flow_kg_h=60,
        reference_voltage_v=reference["nominal"],
        band_v=interval,
        claim_id=MAF_BENCH_CLAIM,
        source_ids=["MAF_EXISTING"],
        flow_inferred=False,
    )
