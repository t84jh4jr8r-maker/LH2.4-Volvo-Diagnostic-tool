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


def running_test_entry(voltage, uncertainty=0.02, timestamp=0):
    return {
        "entry_verified": True, "alignment_verified": True, "timestamp_us": timestamp,
        "lh": reading("LH 5", voltage, uncertainty) | {"timestamp_us": timestamp},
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

    def test_ea_accepts_a_qualified_entry_without_an_eb_snapshot(self):
        for voltage, expected in ((12, "CONDITION_MET"), (0.1, "CONDITION_NOT_MET")):
            with self.subTest(voltage=voltage):
                record = {
                    "powered": True, "capture_integrity_verified": True,
                    "running_test_entry": running_test_entry(voltage),
                }
                report = analyze_tps(record)
                self.assertEqual(report["running_test_entry"]["status"], expected)
                self.assertEqual(report["comparison"], "NOT_EVALUABLE")
                self.assertEqual(report["channels"], {})
                self.assertEqual(report["target_applicability"], "UNVERIFIED")
                for flag in ("cause_confirmed", "vehicle_connection_approved", "absolute_target_threshold_enabled",
                             "wot_missing_fault_enabled", "dtc_213_missing_fault_enabled",
                             "dtm2_333_missing_fault_enabled"):
                    self.assertFalse(report[flag])

    def test_ea_is_absent_when_an_eb_lh_sample_is_the_only_evidence(self):
        report = analyze_tps(snapshot(lh=reading("LH 5", 12), ezk=reading("EZK 20", 0.1)))
        self.assertEqual(report["comparison"], "MISMATCH_CANDIDATE")
        self.assertNotIn("running_test_entry", report)

    def test_ea_rejects_uncertainty_that_crosses_or_touches_the_boundary(self):
        for voltage, uncertainty in ((1.2, 0), (1.21, 0.02), (0.9, 0.3), (1.4, 0.2)):
            with self.subTest(voltage=voltage, uncertainty=uncertainty):
                record = snapshot() | {"running_test_entry": running_test_entry(voltage, uncertainty)}
                self.assertEqual(analyze_tps(record)["running_test_entry"]["status"], "NOT_EVALUABLE")

    def test_ea_requires_verified_entry_alignment_and_matching_integer_timestamps(self):
        for scope, updates, issue in (
            ("entry", {"entry_verified": False}, "RUNNING_TEST_ENTRY_UNVERIFIED"),
            ("entry", {"alignment_verified": 1}, "ENTRY_ALIGNMENT_UNVERIFIED"),
            ("entry", {"timestamp_us": None}, "RUNNING_TEST_ENTRY_UNVERIFIED"),
            ("entry", {"timestamp_us": False}, "RUNNING_TEST_ENTRY_UNVERIFIED"),
            ("entry", {"timestamp_us": 0.0}, "RUNNING_TEST_ENTRY_UNVERIFIED"),
            ("entry", {"timestamp_us": -1}, "RUNNING_TEST_ENTRY_UNVERIFIED"),
            ("lh", {"timestamp_us": None}, "ENTRY_SAMPLE_TIME_UNVERIFIED"),
            ("lh", {"timestamp_us": False}, "ENTRY_SAMPLE_TIME_UNVERIFIED"),
            ("lh", {"timestamp_us": 1}, "ENTRY_SAMPLE_TIME_MISMATCH"),
        ):
            with self.subTest(scope=scope, updates=updates):
                entry = running_test_entry(12)
                (entry if scope == "entry" else entry["lh"]).update(updates)
                report = analyze_tps(snapshot() | {"running_test_entry": entry})
                result = report["running_test_entry"]
                self.assertEqual(result["status"], "NOT_EVALUABLE")
                self.assertIn(issue, result["issues"])

    def test_ea_requires_power_integrity_and_qualified_lh_measurement(self):
        for field in ("powered", "capture_integrity_verified"):
            with self.subTest(field=field):
                record = snapshot() | {field: False, "running_test_entry": running_test_entry(12)}
                self.assertEqual(analyze_tps(record)["running_test_entry"]["status"], "NOT_EVALUABLE")
        for updates in ({"reference_point": "EZK 20"}, {"reference_verified": False}, {"clipped": True},
                        {"calibration_verified": False}, {"voltage_v": None}, {"uncertainty_v": None}):
            with self.subTest(updates=updates):
                entry = running_test_entry(12)
                entry["lh"].update(updates)
                report = analyze_tps(snapshot() | {"running_test_entry": entry})
                self.assertEqual(report["running_test_entry"]["status"], "NOT_EVALUABLE")

    def test_ea_and_eb_evidence_do_not_substitute_for_each_other(self):
        both_high = snapshot(lh=reading("LH 5", 12), ezk=reading("EZK 20", 11.9))
        report = analyze_tps(both_high | {"running_test_entry": running_test_entry(12)})
        self.assertEqual(report["running_test_entry"]["status"], "CONDITION_MET")
        self.assertEqual(report["comparison"], "AGREE")

        record = snapshot(lh=reading("LH 5", 12), ezk=reading("EZK 20", 0.1))
        record["running_test_entry"] = running_test_entry(0.1)
        report = analyze_tps(record)
        self.assertEqual(report["running_test_entry"]["status"], "CONDITION_NOT_MET")
        self.assertEqual(report["comparison"], "MISMATCH_CANDIDATE")
        unsynchronized = analyze_tps(record | {"simultaneous_verified": False})
        self.assertEqual(unsynchronized["running_test_entry"]["status"], "CONDITION_NOT_MET")
        self.assertEqual(unsynchronized["comparison"], "NOT_EVALUABLE")

        for malformed in (None, False, [], {}, running_test_entry(12) | {"lh": []}):
            with self.subTest(malformed=malformed):
                report = analyze_tps(record | {"running_test_entry": malformed})
                self.assertEqual(report["running_test_entry"]["status"], "NOT_EVALUABLE")
                self.assertEqual(report["comparison"], "MISMATCH_CANDIDATE")

    def test_eb3_reports_historical_ezk_service_indications_separately(self):
        report = analyze_tps(snapshot(ezk=reading("EZK 20", 0.1)))
        service = report["eb3_service_reference"]
        self.assertEqual(service["switch_closed_v"], 0)
        self.assertEqual(service["switch_open_v"], 12)
        self.assertEqual(service["signal_pin"], "EZK 7")
        self.assertEqual(service["reference_point"], "EZK 20")
        self.assertTrue(service["approximate"])
        self.assertTrue(service["historical_only"])
        self.assertEqual(service["target_applicability"], "UNVERIFIED")
        self.assertFalse(report["absolute_target_threshold_enabled"])
