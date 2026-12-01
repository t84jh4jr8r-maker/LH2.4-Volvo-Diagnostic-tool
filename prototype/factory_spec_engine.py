"""Compare recorded measurements with an optional caller-supplied reference."""

import json
import math
from pathlib import Path


def finite(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def load_specs(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or not isinstance(data.get("profile"), dict)
            or not isinstance(data.get("specs"), list)):
        raise ValueError("specification data must contain a profile object and specs array")
    ids = set()
    for spec in data["specs"]:
        if not isinstance(spec, dict) or not all(
            isinstance(spec.get(key), str) and spec[key] for key in ("id", "unit", "part")
        ) or not isinstance(spec.get("conditions"), dict):
            raise ValueError("each specification needs id, unit, part, and conditions")
        if spec["id"] in ids:
            raise ValueError("duplicate specification id: " + spec["id"])
        ids.add(spec["id"])
        lo, hi = spec.get("minimum"), spec.get("maximum")
        if "nominal" in spec:
            if not finite(spec["nominal"]) or lo is not None or hi is not None:
                raise ValueError("a nominal specification requires a finite value and no limits")
        elif ((lo is None and hi is None)
              or any(value is not None and not finite(value) for value in (lo, hi))
              or (lo is not None and hi is not None and lo > hi)):
            raise ValueError("a range specification requires valid limits")
    return data


def compare(spec_id, value, unit, conditions, profile, part, uncertainty=None, *, specs=None):
    def result(state, reason, **extra):
        return dict(state=state, reason=reason, spec_id=spec_id, **extra)

    if specs is None:
        return result("NOT_TESTED", "REFERENCE_NOT_PROVIDED")
    spec = next((item for item in specs["specs"] if item["id"] == spec_id), None)
    if spec is None:
        return result("NOT_TESTED", "UNKNOWN_SPEC")
    if profile != specs["profile"] or part != spec["part"]:
        return result("NOT_TESTED", "APPLICABILITY_UNVERIFIED")
    if unit != spec["unit"] or not finite(value) or value < 0:
        return result("INCONCLUSIVE", "INVALID_MEASUREMENT")
    if not isinstance(conditions, dict):
        return result("NOT_TESTED", "CONDITIONS_MISSING")
    for key, expected in spec["conditions"].items():
        if key not in conditions:
            return result("NOT_TESTED", "CONDITION_MISMATCH", condition=key)
        actual = conditions[key]
        if type(expected) is bool:
            matches = actual is expected
        elif finite(expected):
            matches = finite(actual) and actual == expected
        else:
            matches = actual == expected
        if not matches:
            return result("NOT_TESTED", "CONDITION_MISMATCH", condition=key)
    if "nominal" in spec:
        return result("REFERENCE_ONLY", "NO_DOCUMENTED_TOLERANCE", deviation=value - spec["nominal"])
    if not finite(uncertainty) or uncertainty < 0:
        return result("INCONCLUSIVE", "UNCERTAINTY_MISSING_OR_INVALID")
    low, high = value - uncertainty, value + uncertainty
    if not finite(low) or not finite(high):
        return result("INCONCLUSIVE", "INVALID_INTERVAL")
    lo, hi = spec.get("minimum"), spec.get("maximum")
    if (lo is not None and high < lo) or (hi is not None and low > hi):
        state = "OUTSIDE_REFERENCE"
    elif (lo is None or low >= lo) and (hi is None or high <= hi):
        state = "WITHIN_REFERENCE"
    else:
        state = "INCONCLUSIVE"
    return result(state, "MEASUREMENT_COMPARISON_ONLY", source_page=spec.get("page"), interval=[low, high])
