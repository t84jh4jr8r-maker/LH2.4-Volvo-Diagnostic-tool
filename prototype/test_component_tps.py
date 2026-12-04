import unittest

from component_research import analyze, target_profile
from offline_extensions import analyze_session
from specifications import load_domain


def reading(reference, voltage, uncertainty=0.02):
    return {
        "reference_point": reference, "reference_verified": True,
        "calibration_verified": True, "voltage_v": voltage, "uncertainty_v": uncertainty,
    }


def snapshot(**channels):
    return {
        "powered": True, "capture_integrity_verified": True,
        "simultaneous_verified": True, "channels": channels,
    }


def analyze_tps(record):
    return analyze({"profile": target_profile(), "tps": record})["analyses"]["tps"]


class TPSResearchTests(unittest.TestCase):
    def test_qualified_shared_net_observation_runs_in_the_existing_session_entrypoint(self):
        record = snapshot(lh=reading("LH 5", 0.1), ezk=reading("EZK 20", 12))
        output = analyze_session({"component_research": {"profile": target_profile(), "tps": record}})
        report = output["component_research"]["analyses"]["tps"]
        self.assertEqual(report["status"], "REFERENCE_ONLY")
        self.assertEqual(report["comparison"], "MISMATCH_CANDIDATE")
        self.assertEqual(report["channels"]["lh"]["signal_pin"], "LH 2")
        self.assertEqual(report["channels"]["ezk"]["signal_pin"], "EZK 7")
        self.assertEqual(report["channels"]["lh"]["status"], "BELOW_REFERENCE")
        self.assertEqual(report["channels"]["ezk"]["status"], "ABOVE_REFERENCE")
        self.assertFalse(report["cause_confirmed"])
        self.assertFalse(report["vehicle_connection_approved"])
        self.assertFalse(report["absolute_target_threshold_enabled"])
        self.assertEqual(report["target_applicability"], "UNVERIFIED")

    def test_agreement_needs_both_valid_synchronized_readings(self):
        record = snapshot(lh=reading("LH 5", 0.1), ezk=reading("EZK 20", 0.12))
        self.assertEqual(analyze_tps(record)["comparison"], "AGREE")
        record["simultaneous_verified"] = False
        report = analyze_tps(record)
        self.assertEqual(report["comparison"], "NOT_EVALUABLE")
        self.assertEqual(report["comparison_issues"], ["SYNCHRONIZATION_UNVERIFIED"])
        self.assertEqual(report["channels"]["ezk"]["status"], "BELOW_REFERENCE")
        record["simultaneous_verified"] = True
        record["channels"].pop("ezk")
        self.assertEqual(analyze_tps(record)["comparison_issues"], ["IDLE_READINGS_NOT_COMPARABLE"])

    def test_uncertainty_including_equality_at_either_edge_does_not_establish_a_state(self):
        for value, error in ((1.2, 0), (1.19, 0.02), (0.9, 0.3), (1.4, 0.2)):
            with self.subTest(voltage=value, uncertainty=error):
                report = analyze_tps(snapshot(lh=reading("LH 5", value, error), ezk=reading("EZK 20", 12)))
                self.assertEqual(report["channels"]["lh"]["status"], "INDETERMINATE")
                self.assertEqual(report["comparison"], "NOT_EVALUABLE")

    def test_bad_reference_quality_and_measurements_are_local_to_the_channel(self):
        for update, issue in (
            ({"reference_point": "LH 5"}, "REFERENCE_UNVERIFIED"),
            ({"calibration_verified": False}, "CALIBRATION_UNVERIFIED"),
            ({"clipped": True}, "INVALID_OR_CLIPPED_SAMPLE"),
            ({"voltage_v": None}, "VOLTAGE_MISSING_OR_INVALID"),
            ({"voltage_v": True}, "VOLTAGE_MISSING_OR_INVALID"),
            ({"uncertainty_v": -0.01}, "UNCERTAINTY_MISSING_OR_INVALID"),
        ):
            with self.subTest(issue=issue, input=update):
                ezk = reading("EZK 20", 12) | update
                report = analyze_tps(snapshot(lh=reading("LH 5", 0.1), ezk=ezk))
                self.assertEqual(report["comparison"], "NOT_EVALUABLE")
                self.assertEqual(report["channels"]["ezk"]["issues"], [issue])
                self.assertIsNone(report["channels"]["ezk"]["voltage_v"])
                self.assertEqual(report["channels"]["lh"]["status"], "BELOW_REFERENCE")

    def test_unpowered_and_unqualified_snapshots_produce_no_state(self):
        record = snapshot(lh=reading("LH 5", 0.1), ezk=reading("EZK 20", 12))
        for flag in ("powered", "capture_integrity_verified"):
            with self.subTest(flag=flag):
                report = analyze_tps(record | {flag: False})
                self.assertEqual(report["status"], "NOT_TESTED")
                self.assertIsNone(report["channels"]["lh"]["voltage_v"])

    def test_wot_stays_raw_and_missing_wot_responses_do_not_create_faults(self):
        record = snapshot(wot_lh=reading("LH 5", 12))
        report = analyze_tps(record)
        self.assertEqual(report["channels"]["wot_lh"]["status"], "RAW_ONLY")
        self.assertEqual(report["channels"]["wot_lh"]["voltage_v"], 12)
        self.assertEqual(report["comparison"], "NOT_EVALUABLE")
        for flag in ("wot_missing_fault_enabled", "dtc_213_missing_fault_enabled", "dtm2_333_missing_fault_enabled"):
            self.assertFalse(report[flag])
        self.assertEqual(analyze_tps(snapshot())["status"], "NOT_TESTED")

    def test_catalog_preserves_evidence_status_and_exact_profile_is_required(self):
        report = analyze({"profile": target_profile() | {"engine": "B230FT"}, "tps": snapshot()})
        self.assertEqual(report["reason"], "TARGET_PROFILE_MISMATCH")
        catalog = {row["id"]: row for row in load_domain("tps")["records"]}
        self.assertEqual(catalog["tps_historical_vst_idle_boundary"]["value"], 1.2)
        self.assertEqual(catalog["tps_provisional_shared_input_loading"]["verification"]["status"], "CALCULATED")
        self.assertTrue(all(row["verification"]["target_status"] == "UNVERIFIED" for row in catalog.values()))
