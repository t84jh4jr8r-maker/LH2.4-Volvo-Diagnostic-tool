"""Regression tests for offline A6 capture observation with synthetic timings."""

from copy import deepcopy
import unittest

from offline_extensions import analyze_session
from test_flash_decode import TIMING, response


def capture_record(edges=(), *, ignition_at=lambda _: True):
    transitions = dict(edges)
    last_time = max(transitions, default=200) + 20
    active = False
    samples = []
    for sequence, timestamp in enumerate(range(0, last_time + 1, 10)):
        if timestamp in transitions:
            active = bool(transitions[timestamp])
        samples.append({
            "seq": sequence,
            "timestamp_us": timestamp,
            "values": {"dlc_active": active, "ignition_on": ignition_at(timestamp)},
        })
    return {
        "socket": "A6",
        "trigger_us": 100,
        "pre_us": 100,
        "post_us": last_time - 100,
        "ignition_state_verified": True,
        "signal_verified": True,
        "mode": 1,
        "response_window_verified": True,
        "timing": dict(TIMING),
        "capture": {
            "provenance": "synthetic",
            "history_complete": True,
            "common_timebase": True,
            "raw": {"max_gap_us": 10, "samples": samples},
        },
    }


def analyze_capture(record):
    return analyze_session({"diagnostic_capture": record})["diagnostic_capture"]


class DLCCaptureTests(unittest.TestCase):
    def test_key_on_complete_grouped_response_is_a_syntax_candidate_only(self):
        for groups, code in (([1, 1, 1], "111"), ([2, 1, 3], "213")):
            with self.subTest(code=code):
                report = analyze_capture(capture_record(response(groups)))
                self.assertEqual(report["status"], "FRAME_CANDIDATE")
                self.assertEqual(report["code"], code)
                self.assertIsNone(report.get("description"))
                self.assertIsNone(report.get("reference"))
                self.assertEqual(report["capture_evidence"], "SIMULATED")
                self.assertEqual(report["target_applicability"], "UNVERIFIED")
                for field in ("active_transmission_enabled", "cause_confirmed", "vehicle_connection_approved",
                              "electrical_limits_verified", "timing_verified_on_vehicle"):
                    self.assertIs(report[field], False)

    def test_caller_labeled_measured_capture_remains_unverified(self):
        record = capture_record(response([1, 1, 1]))
        record["capture"]["provenance"] = "measured"
        report = analyze_capture(record)
        self.assertEqual(report["status"], "FRAME_CANDIDATE")
        self.assertEqual(report["capture_evidence"], "UNVERIFIED")

    def test_key_off_activity_cannot_be_a_code_even_when_it_looks_grouped(self):
        record = capture_record(response([1, 1, 1]), ignition_at=lambda _: False)
        for field in ("mode", "response_window_verified", "timing"):
            del record[field]
        report = analyze_capture(record)
        self.assertEqual(report["status"], "KEY_OFF_ACTIVITY")
        self.assertIsNone(report["code"])
        self.assertEqual(report["ignition_timeline"], [
            {"ignition_on": False, "first_sample_us": 0, "last_sample_us": 2620},
        ])
        self.assertFalse(report["shutdown_transients"])
        self.assertIs(report["vehicle_connection_approved"], False)

    def test_key_off_without_led_activity_is_reported_separately(self):
        report = analyze_capture(capture_record(ignition_at=lambda _: False))
        self.assertEqual(report["status"], "KEY_OFF_WINDOW")
        self.assertIsNone(report["code"])
        self.assertFalse(report["shutdown_transients"])

    def test_shutdown_preserves_the_original_selected_samples_and_withholds_a_code(self):
        record = capture_record(response([1, 1, 1]), ignition_at=lambda timestamp: timestamp < 300)
        record["pre_us"] = 90
        before = deepcopy(record)
        report = analyze_capture(record)
        self.assertEqual(record, before)
        self.assertIsNone(report["code"])
        self.assertEqual(report["raw"]["samples"], before["capture"]["raw"]["samples"][1:])
        self.assertEqual(report["ignition_timeline"], [
            {"ignition_on": True, "first_sample_us": 10, "last_sample_us": 290},
            {"ignition_on": False, "first_sample_us": 300, "last_sample_us": 2620},
        ])
        self.assertEqual(report["shutdown_transients"], [
            {"key_off_between_us": [290, 300], "active_sample_count": 20, "active_sample_span_us": [1300, 2590]},
        ])

    def test_equal_ignition_endpoints_do_not_hide_an_intervening_off_window(self):
        record = capture_record(response([1, 1, 1]), ignition_at=lambda timestamp: not 300 <= timestamp < 900)
        report = analyze_capture(record)
        self.assertIsNone(report["code"])
        self.assertEqual([epoch["ignition_on"] for epoch in report["ignition_timeline"]], [True, False, True])
        self.assertEqual(report["shutdown_transients"], [
            {"key_off_between_us": [290, 300], "active_sample_count": 0, "active_sample_span_us": None},
        ])

    def test_steady_on_rejects_ungrouped_or_incomplete_frames(self):
        for edges in (response([12]), response([1, 1, 1])[:-1], response([1, 1]), response([1, 1, 1], pulse=110)):
            with self.subTest(edges=edges):
                report = analyze_capture(capture_record(edges))
                self.assertEqual(report["status"], "INVALID_FRAME")
                self.assertIsNone(report["code"])

    def test_steady_on_requires_a6_scope_and_verified_dtm1_response_context(self):
        for field, value in (("socket", "A2"), ("socket", None), ("mode", 2), ("mode", True), ("mode", None),
                             ("response_window_verified", False), ("response_window_verified", None),
                             ("timing", None), ("timing", {"pulse_min_us": 90})):
            with self.subTest(field=field, value=value):
                record = capture_record(response([1, 1, 1]))
                if value is None:
                    record.pop(field)
                else:
                    record[field] = value
                report = analyze_capture(record)
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertIsNone(report["code"])

    def test_unverified_capture_and_signal_never_generate_an_observation(self):
        for field in ("ignition_state_verified", "signal_verified", "history_complete", "common_timebase"):
            with self.subTest(field=field):
                record = capture_record(response([1, 1, 1]))
                target = record if field in record else record["capture"]
                target[field] = False
                report = analyze_capture(record)
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertIsNone(report["code"])

    def test_unqualified_raw_samples_cannot_promote_a_frame(self):
        for defect in ("sequence_gap", "timestamp_gap", "no_gap_limit", "dropped_samples", "clipped", "reset",
                       "missing_activity", "missing_ignition", "non_boolean_activity", "non_boolean_ignition"):
            with self.subTest(defect=defect):
                record = capture_record(response([1, 1, 1]))
                raw = record["capture"]["raw"]
                sample = raw["samples"][5]
                if defect == "sequence_gap":
                    raw["samples"].pop(5)
                elif defect == "timestamp_gap":
                    raw["max_gap_us"] = 9
                elif defect == "no_gap_limit":
                    del raw["max_gap_us"]
                elif defect == "dropped_samples":
                    sample[defect] = 1
                elif defect in ("clipped", "reset"):
                    sample[defect] = True
                elif defect == "missing_activity":
                    del sample["values"]["dlc_active"]
                elif defect == "missing_ignition":
                    del sample["values"]["ignition_on"]
                elif defect == "non_boolean_activity":
                    sample["values"]["dlc_active"] = 0
                else:
                    sample["values"]["ignition_on"] = 1
                report = analyze_capture(record)
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertIsNone(report["code"])

    def test_extension_remains_optional(self):
        self.assertNotIn("diagnostic_capture", analyze_session({}))
