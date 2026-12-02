from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from capture_replay import replay


def recording():
    return {
        "provenance": "synthetic",
        "history_complete": True,
        "common_timebase": True,
        "raw": {
            "max_gap_us": 15,
            "samples": [
                {"seq": index, "timestamp_us": t, "values": {"lh35": index, "d1": True}}
                for index, t in enumerate((80, 90, 100, 110, 120))
            ],
        },
    }


def test_replays_same_window_on_common_clock_and_preserves_raw():
    capture = recording()
    capture["derived"] = {
        "smoothed": {
            "processing_version": "example-v2",
            "processing_delay_us": 5,
            "samples": [
                {"seq": i, "timestamp_us": t, "values": {"lh35": 12.0}}
                for i, t in enumerate((85, 95, 105, 115))
            ],
        },
    }
    before = deepcopy(capture)
    args = {"trigger_us": 100, "pre_us": 10, "post_us": 10}
    result = replay(capture, **args)
    assert replay(capture, **args) == result
    assert result["status"] == "WINDOW_SELECTED"
    assert result["evidence"] == "SIMULATED"
    assert result["vehicle_connection_approved"] is False
    assert result["raw"]["samples"] == before["raw"]["samples"][1:4]
    derived = result["derived"]["smoothed"]
    assert [sample["timestamp_us"] for sample in derived["samples"]] == [95, 105]
    assert (derived["processing_version"], derived["processing_delay_us"]) == ("example-v2", 5)
    result["raw"]["samples"][0]["values"]["lh35"] = 99
    assert capture == before


def test_reports_incomplete_window_and_boundary_gaps():
    capture = recording()
    capture["raw"]["samples"].pop(1)
    result = replay(capture, trigger_us=100, pre_us=11, post_us=25)
    assert result["status"] == "INDETERMINATE"
    assert result["raw"]["issues"] == ["PARTIAL_COVERAGE", "SEQUENCE_GAP", "TIMESTAMP_GAP"]
    assert [sample["timestamp_us"] for sample in result["raw"]["samples"]] == [100, 110, 120]
    empty = replay(capture, trigger_us=200, pre_us=0, post_us=0)
    assert empty["raw"]["issues"] == ["NO_SAMPLES", "PARTIAL_COVERAGE"]


def test_flags_recorded_loss_and_preserves_time_reversal_for_inspection():
    capture = recording()
    samples = capture["raw"]["samples"]
    samples[2].update(clipped=True, valid=False, dropped_samples=1)
    samples[3].update(reset=True, seq=0, timestamp_us=95)
    result = replay(capture, trigger_us=100, pre_us=10, post_us=10)
    assert result["status"] == "INDETERMINATE"
    assert {
        "CLIPPED", "INVALID_SAMPLE", "DROPPED_SAMPLES", "RESET",
        "CLOCK_NOT_INCREASING", "SEQUENCE_NOT_INCREASING",
    } <= set(result["raw"]["issues"])
    assert [sample["timestamp_us"] for sample in result["raw"]["samples"]] == [90, 100, 95]


def test_reports_an_omitted_signal_when_the_channel_is_expected():
    capture = recording()
    capture["raw"]["expected_channels"] = ["lh35", "d1"]
    del capture["raw"]["samples"][2]["values"]["d1"]
    result = replay(capture, trigger_us=100, pre_us=10, post_us=10)
    assert result["status"] == "INDETERMINATE"
    assert result["raw"]["issues"] == ["MISSING_CHANNELS"]
    assert result["raw"]["missing_channels"] == ["d1"]


def test_does_not_invent_gap_limit_or_certify_measurements():
    capture = recording()
    del capture["raw"]["max_gap_us"]
    capture.update(provenance="measured", common_timebase=False, history_complete=False)
    capture["raw"]["samples"] = [
        {"seq": 0, "timestamp_us": 1, "values": {"supply": 0}},
        {"seq": 1, "timestamp_us": 1000, "values": {"supply": 0}},
    ]
    result = replay(capture, trigger_us=500, pre_us=499, post_us=500)
    assert result["raw"]["issues"] == []
    assert result["status"] == "INDETERMINATE"
    assert result["source_issues"] == ["CAPTURE_HISTORY_UNVERIFIED", "TIMEBASE_UNVERIFIED"]
    assert result["provenance"] == "measured"
    assert result["evidence"] == "UNVERIFIED"
    assert result["vehicle_connection_approved"] is False


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "3"])
def test_rejects_malformed_recorded_values(value):
    capture = recording()
    capture["raw"]["samples"][0]["values"]["lh35"] = value
    with pytest.raises(ValueError, match="finite numbers"):
        replay(capture, trigger_us=100, pre_us=10, post_us=10)


def test_cli_is_deterministic_and_does_not_rewrite_capture(tmp_path):
    endpoint = Path(__file__).resolve().parents[1] / "capture_replay.py"
    path = tmp_path / "sample.json"
    original = json.dumps(recording()).encode()
    path.write_bytes(original)
    command = [
        sys.executable, str(endpoint), str(path),
        "--trigger-us", "100", "--pre-us", "10", "--post-us", "10",
    ]
    first = subprocess.check_output(command)
    assert first == subprocess.check_output(command)
    assert json.loads(first)["window_us"] == {"start": 90, "trigger": 100, "end": 110}
    assert path.read_bytes() == original
