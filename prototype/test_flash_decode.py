"""Synthetic flash responses exercise bounds without assuming vehicle timings."""

import unittest

from manual31361 import decode_groups, scan_codes
from manual_extended import decode_edges
from manual_review import decode_voltage
from offline_extensions import analyze_session


TIMING = {
    "pulse_min_us": 90,
    "pulse_max_us": 110,
    "intra_min_us": 70,
    "intra_max_us": 130,
    "group_min_us": 1000,
    "group_max_us": 1300,
}
QUALITY = {"continuity": True, "complete": True}
VOLTAGE = {"low_v": 2, "high_v": 8, "max_gap_us": 10, "active_low": False}


def response(groups, *, pulse=100, intra=100, group=1100):
    edges = []
    tick = 100
    for count in groups:
        for _ in range(count):
            edges.extend([[tick, 1], [tick + pulse, 0]])
            tick += pulse + intra
        tick += group - intra
    return edges


def voltage_samples(edges, *, active_low=False):
    changes = dict(edges)
    level = 0
    samples = []
    for timestamp in range(0, edges[-1][0] + 20, 10):
        level = changes.get(timestamp, level)
        samples.append([timestamp, 12 * (1 - level if active_low else level)])
    return samples


class FlashDecodeTests(unittest.TestCase):
    def decode(self, edges, **overrides):
        return decode_edges(edges, **(TIMING | QUALITY | overrides))

    def decode_samples(self, samples, **overrides):
        return decode_voltage(samples, **(TIMING | QUALITY | VOLTAGE | overrides))

    def test_dtm1_213_and_wrong_modes(self):
        edges = response([2, 1, 3])
        dtc = self.decode(edges)
        self.assertEqual(dtc["code"], "213")
        self.assertEqual(dtc["status"], "DECODED_REFERENCE")
        self.assertEqual(dtc["reference"]["namespace"], "dtm1_dtc")
        self.assertEqual(dtc["reference"]["description"], "Full load switch")
        self.assertEqual(dtc["reference"]["socket"], "A2")
        self.assertEqual(dtc["reference"]["target_applicability"], "UNVERIFIED")
        self.assertFalse(dtc["timing_verified_on_vehicle"])

        wrong_context = self.decode(edges, mode=2)
        self.assertEqual(wrong_context["status"], "DECODED_UNMAPPED")
        self.assertEqual(wrong_context["reference"]["namespace"], "dtm2_input_confirmation")
        self.assertIsNone(wrong_context["reference"]["description"])
        with self.assertRaises(ValueError):
            self.decode(edges, mode=True)

    def test_dtm2_citations_and_labels(self):
        expected = {
            "124": "Gear selector",
            "114": "AC request",
            "134": "AC compressor",
            "331": "RPM input",
            "332": "Idle switch",
            "333": "Full load switch",
        }
        for code, label in expected.items():
            with self.subTest(code=code):
                confirmation = decode_groups([int(digit) for digit in code], mode=2)
                self.assertEqual(confirmation["namespace"], "dtm2_input_confirmation")
                self.assertEqual(confirmation["description"], label)
                self.assertEqual(confirmation["source_locator"], "A9–A13, printed pp.29–31")
                self.assertIsNone(decode_groups([int(digit) for digit in code])["description"])

        selector = decode_groups([1, 2, 4], mode=2)
        self.assertIn("idle-speed compensation", selector["scope_note"])

    def test_dtc_read_cycle_repeats_first_code_only(self):
        cycle = scan_codes(["213", "121", "131", "213"])
        self.assertEqual(cycle["status"], "COMPLETE_REFERENCE")
        self.assertEqual(cycle["codes"], ["213", "121", "131"])
        self.assertEqual(scan_codes(["213", "121", "121"])["status"], "INCONSISTENT")
        self.assertEqual(scan_codes(["213", "121"])["status"], "INCOMPLETE")
        self.assertEqual(scan_codes(["124"])["status"], "UNKNOWN_CODE")
        self.assertEqual(scan_codes([["213"]])["status"], "UNKNOWN_CODE")

    def test_incomplete_or_noisy_edges(self):
        edges = response([2, 1, 3])
        invalid = (edges[:-1], response([2, 1]), edges[:2] + [[205, 1], [215, 0]] + edges[2:])
        for observed in invalid:
            with self.subTest(edges=observed):
                self.assertIsNone(self.decode(observed)["code"])
        self.assertIsNone(self.decode(edges, complete=False)["code"])
        self.assertIsNone(self.decode(edges, continuity=False)["code"])

    def test_timing_bounds_are_inclusive_and_disjoint(self):
        for pulse, intra, group in ((90, 70, 1000), (110, 130, 1300)):
            edges = response([2, 1, 3], pulse=pulse, intra=intra, group=group)
            with self.subTest(pulse=pulse, intra=intra, group=group):
                self.assertEqual(self.decode(edges)["code"], "213")

        for change in ({"pulse": 89}, {"intra": 131}, {"group": 1301}):
            with self.subTest(change=change):
                self.assertIsNone(self.decode(response([2, 1, 3], **change))["code"])
        self.assertIsNone(self.decode(response([2, 1, 3]), intra_max_us=1000)["code"])

    def test_invalid_digits_events_and_bounds(self):
        for groups in ([0, 1, 3], [10, 1, 3], [True, 1, 3], [2, 1, 3, 3]):
            with self.subTest(groups=groups):
                with self.assertRaises(ValueError):
                    decode_groups(groups)
        self.assertIsNone(self.decode(response([10, 1, 3]))["code"])

        events = response([2, 1, 3])
        invalid_edges = ([True, 1], [100, True], [float("inf"), 1])
        for edge in invalid_edges:
            with self.subTest(edge=edge):
                self.assertIsNone(self.decode([edge] + events[1:])["code"])
        self.assertIsNone(self.decode(events, pulse_min_us=True)["code"])

    def test_voltage_reuses_timing_checks_and_dtm2_reference(self):
        edges = response([1, 2, 4])
        capture = voltage_samples(edges, active_low=True)
        accepted = self.decode_samples(capture, active_low=True, mode=2)
        self.assertEqual(accepted["code"], "124")
        self.assertEqual(accepted["reference"]["namespace"], "dtm2_input_confirmation")
        self.assertEqual(accepted["sampling_uncertainty_us"], 10)
        self.assertFalse(accepted["timing_verified_on_vehicle"])
        self.assertEqual(self.decode_samples(capture, active_low=True)["status"], "DECODED_UNMAPPED")

        wide_pulse = voltage_samples(response([2, 1, 3], pulse=110))
        self.assertIsNone(self.decode_samples(wide_pulse)["code"])
        self.assertIsNone(self.decode_samples(capture, active_low=True, intra_min_us=0)["code"])
        self.assertIsNone(self.decode_samples(capture, active_low=True, intra_max_us=1001)["code"])

    def test_voltage_rejects_truncation_sampling_gaps_and_nonfinite_values(self):
        edges = response([2, 1, 3])
        capture = voltage_samples(edges)
        self.assertEqual(self.decode_samples(capture)["code"], "213")
        truncated = [sample for sample in capture if sample[0] < edges[-1][0]]
        self.assertIsNone(self.decode_samples(truncated)["code"])
        self.assertIsNone(self.decode_samples(capture[:3] + capture[4:])["code"])
        for voltage in (True, float("nan"), float("inf"), 10**400):
            with self.subTest(voltage_type=type(voltage)):
                self.assertIsNone(self.decode_samples([[0, voltage]] + capture[1:])["code"])
        self.assertIsNone(self.decode_samples(capture, low_v=float("nan"))["code"])

    def test_session_surfaces_dtm_namespaces_and_repeat_status(self):
        report = analyze_session({
            "manual_codes": [{"code": "213"}, {"code": "124", "mode": 2}],
            "manual_dtc_scans": [["213", "121", "213"]],
            "input_groups": [[3, 3, 2]],
        })
        manual = report["manual_reference"]
        self.assertEqual([item["code"] for item in manual["dtc"]], ["213"])
        self.assertEqual([item["code"] for item in manual["input_confirmations"]], ["124"])
        self.assertEqual(manual["input_groups"][0]["code"], "332")
        self.assertEqual(manual["dtc_scans"][0]["status"], "COMPLETE_REFERENCE")
        self.assertFalse(report["vehicle_connection_allowed"])
