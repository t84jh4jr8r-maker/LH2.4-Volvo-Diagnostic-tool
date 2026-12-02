"""Shared input validation and catalog access for offline component research."""

from pathlib import Path
import sys

from factory_spec_engine import finite


# The prototype entrypoint is also invoked directly as a script.
ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from specifications import load_domain


def num(value):
    return finite(value) and abs(value) <= 1e15


def require_number(value, name, minimum=None, maximum=None):
    if (not num(value) or (minimum is not None and value < minimum)
            or (maximum is not None and value > maximum)):
        raise ValueError(f"invalid {name}")
    return float(value)


def normalize_part(part):
    if not isinstance(part, str):
        return None
    digits = part.replace(" ", "").replace("-", "")
    return digits if digits.isascii() and digits.isdigit() else None


def result(status="REFERENCE_ONLY", **fields):
    return {
        **fields,
        "status": status,
        "cause_confirmed": False,
        "target_applicability": "UNVERIFIED",
        "vehicle_connection_approved": False,
    }


def claim_value(domain, record_id):
    record = next((row for row in load_domain(domain)["records"] if row["id"] == record_id), None)
    if record is None:
        raise ValueError(f"missing component research record: {record_id}")
    return record["value"]


def bounds(value, uncertainty, lo, hi):
    value = require_number(value, "measurement", 0)
    uncertainty = require_number(uncertainty, "uncertainty", 0)
    low, high = max(0, value - uncertainty), value + uncertainty
    if high < lo or low > hi:
        return "OUTSIDE_REFERENCE"
    if low >= lo and high <= hi:
        return "WITHIN_REFERENCE"
    return "INCONCLUSIVE_BOUNDARY"


def qualified_samples(record, channels):
    if not isinstance(record, dict):
        raise ValueError("capture must be an object")
    rows = record.get("samples", [])
    max_dt = record.get("max_interval_us")
    if not isinstance(rows, list) or type(max_dt) is not int or max_dt <= 0:
        raise ValueError("capture requires samples and a positive max_interval_us")
    issues = {key for key in ("calibration_verified", "capture_integrity_verified",
                              "reference_verified", "simultaneous_verified")
              if record.get(key) is not True}
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("each sample must be an object")
    has_sequence = any("seq" in row for row in rows)
    previous_time = previous_seq = None
    for row in rows:
        timestamp = row.get("t_us")
        if type(timestamp) is not int or timestamp < 0 or (
                previous_time is not None and previous_time >= timestamp):
            raise ValueError("sample timestamps must be strictly increasing nonnegative integers")
        if previous_time is not None and timestamp - previous_time > max_dt:
            issues.add("SAMPLE_GAP")
        if (row.get("valid", True) is not True or row.get("clipped", False) is not False
                or any(not num(row.get(channel)) for channel in channels)):
            issues.add("INVALID_OR_CLIPPED_SAMPLE")
        if row.get("reset", False) is not False:
            issues.add("RESET_OR_UNVERIFIED")
        if type(row.get("dropped_samples", 0)) is not int or row.get("dropped_samples", 0) != 0:
            issues.add("DROPPED_SAMPLES_OR_UNVERIFIED")
        if has_sequence:
            sequence = row.get("seq")
            if type(sequence) is not int or sequence < 0 or (
                    previous_seq is not None and sequence != previous_seq + 1):
                issues.add("SEQUENCE_GAP_OR_UNVERIFIED")
            previous_seq = sequence if type(sequence) is int else None
        previous_time = timestamp
    if len(rows) < 2:
        issues.add("INSUFFICIENT_SAMPLES")
    return rows, sorted(issues)


def transitions(rows, channel, low, high):
    state = None
    edges = []
    for row in rows:
        value = row[channel]
        new_state = 0 if value <= low else 1 if value >= high else state
        if state is not None and state != new_state:
            edges.append((row["t_us"], new_state))
        state = new_state
    return edges
