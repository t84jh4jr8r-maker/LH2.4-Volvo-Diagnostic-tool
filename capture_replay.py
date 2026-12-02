"""Select a pre/post-trigger window from an existing common-clock JSON recording."""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path


def _unsigned_integer(value):
    return type(value) is int and value >= 0


def _sample_position(sample):
    if not isinstance(sample, dict):
        raise ValueError("each sample must be an object")
    timestamp = sample.get("timestamp_us")
    sequence = sample.get("seq")
    if not _unsigned_integer(timestamp) or not _unsigned_integer(sequence):
        raise ValueError("sample timestamp_us and seq must be nonnegative integers")
    values = sample.get("values")
    if not isinstance(values, dict) or not values:
        raise ValueError("sample values must be a nonempty channel object")
    if any(
        not isinstance(channel, str) or not channel
        or (value is not None and type(value) not in (bool, int, float))
        or (type(value) is float and not math.isfinite(value))
        for channel, value in values.items()
    ):
        raise ValueError("sample values must use channel names and finite numbers, booleans, or null")
    if any(field in sample and type(sample[field]) is not bool for field in ("valid", "clipped", "reset")):
        raise ValueError("sample valid, clipped and reset flags must be boolean")
    if "dropped_samples" in sample and not _unsigned_integer(sample["dropped_samples"]):
        raise ValueError("sample dropped_samples must be a nonnegative integer")
    return timestamp, sequence


def _select_stream(stream, start, end):
    if not isinstance(stream, dict) or not isinstance(stream.get("samples"), list):
        raise ValueError("each stream must contain a samples array")
    max_gap = stream.get("max_gap_us")
    if max_gap is not None and (not _unsigned_integer(max_gap) or max_gap == 0):
        raise ValueError("max_gap_us must be a positive integer or null")
    expected_channels = stream.get("expected_channels", [])
    if (not isinstance(expected_channels, list)
            or any(not isinstance(name, str) or not name.strip() for name in expected_channels)
            or len(expected_channels) != len(set(expected_channels))):
        raise ValueError("expected_channels must be distinct channel names")
    expected = set(expected_channels)

    selected = []
    issues = set()
    missing_channels = set()
    first_time = last_time = previous_seq = None
    for sample in stream["samples"]:
        timestamp, sequence = _sample_position(sample)
        if first_time is None:
            first_time = timestamp
        in_window = start <= timestamp <= end
        # Inspect intervals overlapping the request, even if one endpoint falls outside it.
        interval_overlaps = last_time is not None and last_time < end and timestamp > start
        if last_time is not None and timestamp <= last_time:
            issues.add("CLOCK_NOT_INCREASING")
        if previous_seq is not None and sequence <= previous_seq:
            issues.add("SEQUENCE_NOT_INCREASING")
        if interval_overlaps:
            if sequence > previous_seq + 1:
                issues.add("SEQUENCE_GAP")
            if max_gap is not None and timestamp - last_time > max_gap:
                issues.add("TIMESTAMP_GAP")
        if interval_overlaps or in_window:
            if sample.get("reset") is True:
                issues.add("RESET")
            if sample.get("dropped_samples", 0) > 0:
                issues.add("DROPPED_SAMPLES")
        if in_window:
            selected.append(deepcopy(sample))
            missing_channels.update(expected - sample["values"].keys())
            if sample.get("clipped") is True:
                issues.add("CLIPPED")
            if sample.get("valid") is False or any(value is None for value in sample["values"].values()):
                issues.add("INVALID_SAMPLE")
        last_time, previous_seq = timestamp, sequence

    if first_time is None or first_time > start or last_time < end:
        issues.add("PARTIAL_COVERAGE")
    if not selected:
        issues.add("NO_SAMPLES")
    if missing_channels:
        issues.add("MISSING_CHANNELS")
    return {
        "status": "INDETERMINATE" if issues else "WINDOW_SELECTED",
        "issues": sorted(issues),
        "max_gap_us": max_gap,
        "missing_channels": sorted(missing_channels),
        "samples": selected,
    }


def replay(capture, *, trigger_us, pre_us, post_us):
    """Replay inclusive timestamps in input order, keeping derived data separate.

    The caller attests the common clock and capture continuity. Sequence numbers
    increase by one per sample in each stream. Optional dropped_samples counts
    losses since the previous sample, and max_gap_us is a per-stream bound.
    A measured provenance label is caller-reported and remains UNVERIFIED.
    Processing delay is carried as metadata without shifting sample timestamps.
    """
    if not isinstance(capture, dict):
        raise ValueError("capture must be an object")
    if not all(_unsigned_integer(value) for value in (trigger_us, pre_us, post_us)):
        raise ValueError("trigger_us, pre_us and post_us must be nonnegative integers")
    provenance = capture.get("provenance")
    if provenance not in ("synthetic", "measured"):
        raise ValueError("provenance must be synthetic or measured")
    if any(type(capture.get(field)) is not bool for field in ("history_complete", "common_timebase")):
        raise ValueError("history_complete and common_timebase must be boolean")

    start, end = trigger_us - pre_us, trigger_us + post_us
    raw = _select_stream(capture.get("raw"), start, end)
    source_issues = []
    if not capture["history_complete"]:
        source_issues.append("CAPTURE_HISTORY_UNVERIFIED")
    if not capture["common_timebase"]:
        source_issues.append("TIMEBASE_UNVERIFIED")

    streams = capture.get("derived", {})
    if not isinstance(streams, dict):
        raise ValueError("derived must be an object of named streams")
    derived = {}
    for name, stream in streams.items():
        if not isinstance(name, str) or not name or not isinstance(stream, dict):
            raise ValueError("derived streams must have a nonempty name and an object value")
        version = stream.get("processing_version")
        delay = stream.get("processing_delay_us")
        if not isinstance(version, str) or not version.strip() or not _unsigned_integer(delay):
            raise ValueError("derived streams require processing_version and nonnegative processing_delay_us")
        derived[name] = {
            **_select_stream(stream, start, end),
            "processing_version": version,
            "processing_delay_us": delay,
        }

    return {
        "status": "INDETERMINATE" if source_issues or raw["issues"] else "WINDOW_SELECTED",
        "source_issues": source_issues,
        "provenance": provenance,
        "evidence": "SIMULATED" if provenance == "synthetic" else "UNVERIFIED",
        "vehicle_connection_approved": False,
        "window_us": {"start": start, "trigger": trigger_us, "end": end},
        "raw": raw,
        "derived": derived,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--trigger-us", type=int, required=True)
    parser.add_argument("--pre-us", type=int, required=True)
    parser.add_argument("--post-us", type=int, required=True)
    args = parser.parse_args()
    try:
        record = json.loads(args.capture.read_text(encoding="utf-8"))
        result = replay(record, trigger_us=args.trigger_us, pre_us=args.pre_us, post_us=args.post_us)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError) as error:
        parser.exit(1, f"capture replay: {error}\n")


if __name__ == "__main__":
    main()
