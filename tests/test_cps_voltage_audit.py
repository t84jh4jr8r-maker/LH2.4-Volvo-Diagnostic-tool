import pytest

from cps_voltage_audit import audit_capture


CHECKS = ("calibration_verified", "simultaneous_verified", "reference_verified",
          "capture_integrity_verified")


def recording():
    return {**dict.fromkeys(CHECKS, True), "max_interval_us": 20,
            "samples": [{"t_us": t, "v10": 0, "v23": 1} for t in (0, 10, 20)]}


@pytest.mark.parametrize("field", CHECKS)
@pytest.mark.parametrize("value", [None, False, 1, "true"])
def test_attestations_require_literal_true(field, value):
    capture = recording()
    qualified = audit_capture(capture)
    assert qualified["status"] == "QUALIFIED_CAPTURE_ONLY"
    if value is None:
        del capture[field]
    else:
        capture[field] = value
    result = audit_capture(capture)
    assert result["status"] == "UNQUALIFIED_CAPTURE"
    assert result["unverified_checks"] == [field]
    for report in (qualified, result):
        assert report["vehicle_connection_approved"] is False
        assert report["oem_meter_equivalence_verified"] is False
        assert report["sensor_max_rating_v"] is report["common_mode_rating_v"] is None


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), 10**400])
def test_invalid_middle_sample_breaks_both_intervals(value):
    capture = recording()
    capture["samples"][1]["v23"] = value
    result = audit_capture(capture)
    assert result["invalid_or_clipped"] == 1
    assert result["gap_intervals"] == 2
    assert result["integrated_duration_us"] == 0
    assert result["calculated_diff_ac_rms_v"] is None
    assert result["status"] == "UNQUALIFIED_CAPTURE"


@pytest.mark.parametrize(("field", "value"), [
    ("t_us", 10), ("t_us", 9), ("t_us", True), ("max_interval_us", 0),
    ("max_interval_us", True), ("clipped", "false"),
])
def test_invalid_time_and_flags_are_rejected(field, value):
    capture = recording()
    target = capture if field == "max_interval_us" else capture["samples"][2]
    target[field] = value
    with pytest.raises(ValueError):
        audit_capture(capture)


def test_unrepresentable_voltage_span_is_rejected():
    capture = recording()
    capture["samples"][0]["v23"] = -1e308
    capture["samples"][1]["v23"] = 1e308
    with pytest.raises(ValueError, match="span"):
        audit_capture(capture)
