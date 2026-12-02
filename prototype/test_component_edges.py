import unittest

from component_edges import cps_polarity, ignition_reference


def capture(fields, rows):
    return {
        "calibration_verified": True,
        "capture_integrity_verified": True,
        "reference_verified": True,
        "simultaneous_verified": True,
        "max_interval_us": 100,
        "samples": [
            {"t_us": index * 100, **dict(zip(fields, values))}
            for index, values in enumerate(rows)
        ],
    }


class ComponentEdgesTests(unittest.TestCase):
    def test_cps_lead_order_and_hysteresis(self):
        record = capture(("v10", "v23"), [(1, 2), (1, 0.95), (0.95, 1), (3, 1), (0, 1)])
        record["hysteresis_v"] = 0.2
        result = cps_polarity(record)
        self.assertEqual(result["status"], "QUALIFIED_CAPTURE_ONLY")
        self.assertEqual(result["legacy_definition"], "V23-V10")
        self.assertEqual(result["candidate_sensor_definition"], "V10-V23")
        self.assertEqual((result["candidate_min_v"], result["candidate_max_v"]), (-1, 2))
        self.assertEqual((result["legacy_min_v"], result["legacy_max_v"]), (-2, 1))
        self.assertEqual(result["candidate_crossings"], [
            {"candidate_direction": "rising", "observed_us": 300, "sample_bracket_us": [200, 300]},
            {"candidate_direction": "falling", "observed_us": 400, "sample_bracket_us": [300, 400]},
        ])
        self.assertFalse(result["interpolated_crossings"])
        self.assertFalse(result["physical_polarity_verified"])
        self.assertIsNone(result["phase_deg"])

    def test_cps_does_not_claim_unobserved_crossings_or_phase(self):
        record = capture(("v10", "v23"), [(3, 1), (3, 1)])
        record["hysteresis_v"] = 0.2
        result = cps_polarity(record)
        self.assertEqual(result["candidate_crossings"], [])
        self.assertTrue(result["possible_unobserved_transitions"])
        self.assertIsNone(result["phase_deg"])

    def test_cps_rejects_clipped_and_gapped_samples(self):
        record = capture(("v10", "v23"), [(1, 2), (3, 1)])
        record["hysteresis_v"] = 0.2
        record["samples"][1].update(clipped=True, t_us=101)
        result = cps_polarity(record)
        self.assertEqual(result["status"], "NOT_TESTED")
        self.assertIn("INVALID_OR_CLIPPED_SAMPLE", result["issues"])
        self.assertIn("SAMPLE_GAP", result["issues"])
        self.assertNotIn("candidate_crossings", result)

    def test_bosch_124_counts_complete_high_input_pulses_only(self):
        record = capture(("trigger_v",), [(5,), (0,), (0,), (5,), (5,), (0,), (5,)])
        record.update(part="0 227 100 124", low_v=1.0, high_v=3.0)
        result = ignition_reference(record)
        self.assertEqual(result["status"], "QUALIFIED_CAPTURE_ONLY")
        self.assertEqual(result["falling_edge_t_us"], [100, 500])
        self.assertEqual(result["falling_edge_sample_bounds_us"], [[0, 100], [400, 500]])
        self.assertEqual(result["observed_high_pulse_width_us"], [200])
        self.assertFalse(result["high_width_is_verified_dwell"])
        self.assertFalse(result["spark_confirmed"])
        self.assertTrue(result["possible_unobserved_transitions"])
        self.assertIsNone(result["clamp_rating_v"])

    def test_145_and_other_parts_never_reach_the_124_analysis(self):
        for part in ("0227100145", "3501921-5", None):
            with self.subTest(part=part):
                result = ignition_reference({"part": part})
                self.assertEqual(result["status"], "NOT_TESTED")
                self.assertEqual(result["reason"], "124_ONLY_NO_145_SUBSTITUTION")
                self.assertFalse(result["spark_confirmed"])

    def test_trigger_requires_qualified_unclipped_samples_and_ordered_thresholds(self):
        record = capture(("trigger_v",), [(0,), (5,)])
        record.update(part="0227100124", low_v=4.0, high_v=3.0)
        with self.assertRaisesRegex(ValueError, "thresholds must be ordered"):
            ignition_reference(record)
        record["samples"][0]["clipped"] = True
        result = ignition_reference(record)
        self.assertEqual(result["status"], "NOT_TESTED")
        self.assertNotIn("falling_edge_t_us", result)
