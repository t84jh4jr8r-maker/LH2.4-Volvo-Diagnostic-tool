import json
from pathlib import Path
import subprocess
import sys
import unittest

from component_research import analyze, load_db, part_reference, target_profile, timer_candidate
from component_sensors import ect_capture
from offline_extensions import analyze_session


REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "examples/component_research_synthetic.json"


class ComponentIntegration(unittest.TestCase):
    def test_optional_input_preserves_existing_session_entrypoint(self):
        original = analyze_session({})
        self.assertNotIn("component_research", original)
        extended = analyze_session({"component_research": {"profile": target_profile(), "rom_timer": {}}})
        self.assertFalse(extended.pop("component_research")["vehicle_connection_approved"])
        self.assertEqual(original, extended)
        with self.assertRaisesRegex(ValueError, "must be an object"):
            analyze_session({"component_research": []})

    def test_scope_and_unknown_inputs(self):
        self.assertEqual(analyze({"profile": {"engine": "B230FT"}})["status"], "NOT_TESTED")
        with self.assertRaisesRegex(ValueError, "unknown component research inputs"):
            analyze({"profile": target_profile(), "send": True})

    def test_timer_calculation_does_not_recognize_an_image_from_the_vector_alone(self):
        synthetic = bytearray(32768)
        synthetic[0x000B:0x000E] = bytes((0x02, 0x04, 0xE4))
        timer = timer_candidate(rom=bytes(synthetic))
        self.assertEqual(timer["status"], "UNVERIFIED_ROM")
        self.assertTrue(timer["vector_matches_candidate"])
        self.assertFalse(timer["reference_image_match"])
        self.assertFalse(timer["diagnostic_threshold_enabled"])
        self.assertFalse(timer["physical_clock_verified"])
        self.assertEqual(timer["candidate_frequency_hz"], 97.65625)
        self.assertEqual(timer_candidate({"assumed_clock_hz": 6_000_000})["candidate_frequency_hz"],
                         48.828125)

    def test_parts_query_retains_scope_and_citations(self):
        database = load_db()
        self.assertEqual(len(database["parts"]), 13)
        self.assertEqual(len({claim for row in database["claims"] for claim in row["r9_claim_ids"]}), 51)
        original = part_reference("0 280 140 516")
        self.assertEqual(original["parts"][0]["component"], "iac")
        self.assertTrue(original["claims"])
        self.assertEqual(original["target_applicability"], "UNVERIFIED")
        self.assertEqual(part_reference("0280150804")["parts"][0]["component"], "turbo_injector")
        self.assertEqual(part_reference("unknown")["status"], "NOT_TESTED")

    def test_main_cli_replays_the_bundled_synthetic_example(self):
        response = subprocess.check_output([
            sys.executable, str(REPO / "prototype/component_research.py"),
            str(EXAMPLE),
        ])
        data = json.loads(response)
        self.assertEqual(set(data["analyses"]), {"ect", "ect_capture", "iac", "maf", "rom_timer"})
        self.assertEqual(data["capture_evidence"], "SIMULATED")
        self.assertFalse(data["cause_confirmed"])
        self.assertFalse(data["vehicle_connection_approved"])

    def test_ect_capture_in_integrated_session_reports_each_channel(self):
        report = analyze_session({"component_research": json.loads(EXAMPLE.read_text())})
        capture = report["component_research"]["analyses"]["ect_capture"]
        self.assertEqual(capture["status"], "OBSERVED")
        lh, ezk = (capture["channels"][channel] for channel in ("lh", "ezk"))
        self.assertEqual((lh["signal_pin"], lh["reference_candidate"]), ("LH 13", "LH 5"))
        self.assertEqual((ezk["signal_pin"], ezk["reference_candidate"]), ("EZK 2", "EZK 20"))
        self.assertEqual(lh["voltage_summary_v"], {
            "sample_count": 3, "first": 2.4, "last": 2.38, "min": 2.35, "max": 2.4,
            "uncertainty": 0.02,
        })
        self.assertEqual(ezk["voltage_summary_v"]["min"], 1.88)
        self.assertIsNone(capture["temperature_c"])
        self.assertFalse(capture["cause_confirmed"])
        self.assertFalse(capture["vehicle_connection_approved"])

    def test_ect_channel_failures_do_not_invalidate_a_qualified_other_channel(self):
        for issue, update in (
            ("REFERENCE_UNVERIFIED", {"reference_point": "LH 5"}),
            ("CALIBRATION_UNVERIFIED", {"calibration_verified": False}),
            ("VOLTAGE_UNCERTAINTY_UNVERIFIED", {"uncertainty_v": None}),
            ("VOLTAGE_SAMPLES_MISSING_OR_INVALID", {}),
        ):
            with self.subTest(issue=issue):
                data = json.loads(EXAMPLE.read_text())["ect_capture"]
                data["channels"]["ezk"].update(update)
                if not update:
                    data["capture"]["raw"]["samples"][1]["values"]["ect_ezk_v"] = None
                report = ect_capture(data)
                self.assertEqual(report["status"], "PARTIAL")
                self.assertEqual(report["channels"]["lh"]["status"], "OBSERVED")
                self.assertEqual(report["channels"]["ezk"]["issues"], [issue])
                self.assertIsNone(report["channels"]["ezk"]["voltage_summary_v"])

    def test_ect_capture_rejects_unqualified_windows(self):
        for field, value, issue in (
            ("clipped", True, "CLIPPED"), ("valid", False, "INVALID_SAMPLE"),
            ("reset", True, "RESET"), ("dropped_samples", 1, "DROPPED_SAMPLES"),
        ):
            with self.subTest(issue=issue):
                data = json.loads(EXAMPLE.read_text())["ect_capture"]
                data["capture"]["raw"]["samples"][1][field] = value
                report = ect_capture(data)
                self.assertEqual(report["status"], "NOT_TESTED")
                for channel in report["channels"].values():
                    self.assertIn(issue, channel["issues"])
                    self.assertIsNone(channel["voltage_summary_v"])

    def test_ect_capture_requires_connected_sensor_and_gap_limit(self):
        data = json.loads(EXAMPLE.read_text())["ect_capture"]
        data["sensor_connected"] = False
        data["capture"]["raw"].pop("max_gap_us")
        data["capture"]["common_timebase"] = False
        report = ect_capture(data)
        self.assertEqual(report["status"], "NOT_TESTED")
        self.assertEqual(report["channels"]["lh"]["issues"], [
            "CONNECTED_SENSOR_UNVERIFIED", "SAMPLE_GAP_LIMIT_UNDECLARED", "TIMEBASE_UNVERIFIED",
        ])
