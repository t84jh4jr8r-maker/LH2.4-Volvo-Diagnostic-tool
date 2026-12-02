import json
import unittest

from component_sensors import ect_reference, maf_reference


def ect(**overrides):
    return {
        "part": "0280130032",
        "temp_c": 20,
        "temperature_uncertainty_c": 0,
        "isolated": True,
        "temperature_equilibrated": True,
        "instrument_verified": True,
        "reference_point": "each_pin_to_housing",
        "uncertainty_ohm": 10,
        "legs_ohm": {"lh": 2600, "ezk": 2610},
        **overrides,
    }


def maf(**overrides):
    return {
        "part": "0280212016",
        "flow_kg_h": 60,
        "flow_uncertainty_kg_h": 0,
        "independent_flow_verified": True,
        "conditions_verified": True,
        "service_band": "new",
        "voltage_v": 3.01,
        "uncertainty_v": .001,
        **overrides,
    }


class EctReferenceTests(unittest.TestCase):
    def test_isolated_legs_remain_separate(self):
        report = ect_reference(ect())
        comparisons = report["comparisons"]
        self.assertEqual(
            {(row["source"], row["leg"], row["status"]) for row in comparisons},
            {(source, leg, "WITHIN_REFERENCE")
             for source in ("LH_MANUAL", "SAAB_ECT") for leg in ("lh", "ezk")},
        )
        self.assertEqual(report["observed_leg_difference_ohm"], 10)
        self.assertIsNone(report["leg_difference_threshold_ohm"])
        self.assertFalse(report["cause_confirmed"])

    def test_reference_disagreement_is_not_combined(self):
        report = ect_reference(ect(legs_ohm={"lh": 2300}))
        self.assertEqual(
            {row["source"]: row["status"] for row in report["comparisons"]},
            {"LH_MANUAL": "WITHIN_REFERENCE", "SAAB_ECT": "OUTSIDE_REFERENCE"},
        )
        self.assertEqual(report["target_applicability"], "UNVERIFIED")

    def test_comparison_at_only_one_sources_documented_point(self):
        at_volvo = ect_reference(ect(temp_c=-10, legs_ohm={"lh": 9000}))
        at_saab = ect_reference(ect(temp_c=0, legs_ohm={"lh": 5800}))
        self.assertEqual([row["source"] for row in at_volvo["comparisons"]], ["LH_MANUAL"])
        self.assertEqual([row["source"] for row in at_saab["comparisons"]], ["SAAB_ECT"])

    def test_intermediate_or_uncertain_temperature_has_only_model(self):
        for changes in ({"temp_c": 50}, {"temperature_uncertainty_c": 1}):
            with self.subTest(changes=changes):
                output = ect_reference(ect(**changes))
                self.assertFalse(output["comparisons"])
                self.assertEqual(output["model_status"], "CALCULATED")
                self.assertFalse(output["temperature_model_is_diagnostic_threshold"])

    def test_measurement_conditions_gate_comparison(self):
        for changes in (
            {"part": "0280130039"}, {"isolated": False}, {"instrument_verified": 1},
            {"temperature_equilibrated": False}, {"reference_point": "pin_to_pin"},
            {"uncertainty_ohm": None}, {"temperature_uncertainty_c": None}, {"temp_c": None},
        ):
            with self.subTest(changes=changes):
                report = ect_reference(ect(**changes))
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertFalse(report["comparisons"])

    def test_bool_and_nonfinite_inputs_are_rejected(self):
        for changes in ({"temp_c": True}, {"temperature_uncertainty_c": False},
                        {"uncertainty_ohm": float("inf")}, {"legs_ohm": {"lh": float("nan")}},
                        {"legs_ohm": {"lh_to_ezk": 5200}}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    ect_reference(ect(**changes))

    def test_measurement_uncertainty_can_straddle_a_reference_boundary(self):
        report = ect_reference(ect(legs_ohm={"lh": 2280}))
        self.assertEqual(report["comparisons"][0]["status"], "INCONCLUSIVE_BOUNDARY")
        self.assertIsNone(report.get("observed_leg_difference_ohm"))
        self.assertFalse(report["vehicle_connection_approved"])
        json.dumps(report, allow_nan=False)


class MafReferenceTests(unittest.TestCase):
    def test_documented_016_and_021_parts_can_use_known_bench_point(self):
        for part in ("0280212016", "0 280 212 021"):
            with self.subTest(part=part):
                report = maf_reference(maf(part=part))
                self.assertEqual(report["comparison"], "WITHIN_REFERENCE")
                self.assertEqual(report["reference_flow_kg_h"], 60)
                self.assertEqual(report["claim_id"], "amm_bosch_60_kg_h_bench_example")
                self.assertFalse(report["flow_inferred"])
                self.assertFalse(report["vehicle_connection_approved"])

    def test_service_bands_have_distinct_applicability(self):
        new = maf_reference(maf(voltage_v=3.038))
        used = maf_reference(maf(voltage_v=3.038, service_band="up_to_160000km"))
        self.assertEqual(new["comparison"], "OUTSIDE_REFERENCE")
        self.assertEqual(used["comparison"], "WITHIN_REFERENCE")
        self.assertFalse(new["cause_confirmed"])

    def test_abstains_without_exact_independent_flow_and_measurement(self):
        cases = (
            {"part": "0280212012"}, {"flow_kg_h": 59}, {"flow_uncertainty_kg_h": 1},
            {"flow_uncertainty_kg_h": False}, {"independent_flow_verified": False},
            {"conditions_verified": 1}, {"service_band": None}, {"voltage_v": None},
            {"uncertainty_v": None},
        )
        for changes in cases:
            with self.subTest(changes=changes):
                report = maf_reference(maf(**changes))
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertNotIn("comparison", report)
                self.assertFalse(report["flow_inferred"])

    def test_straddling_and_invalid_voltage_uncertainty(self):
        report = maf_reference(maf(voltage_v=3.03, uncertainty_v=.002))
        self.assertEqual(report["comparison"], "INCONCLUSIVE_BOUNDARY")
        for value in (True, float("inf"), float("nan")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    maf_reference(maf(uncertainty_v=value))
