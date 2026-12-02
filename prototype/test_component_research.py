import json
from pathlib import Path
import subprocess
import sys
import unittest

from component_research import analyze, load_db, part_reference, target_profile, timer_candidate
from offline_extensions import analyze_session


REPO = Path(__file__).resolve().parents[1]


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
            str(REPO / "examples/component_research_synthetic.json"),
        ])
        data = json.loads(response)
        self.assertEqual(set(data["analyses"]), {"ect", "iac", "maf", "rom_timer"})
        self.assertEqual(data["capture_evidence"], "SIMULATED")
        self.assertFalse(data["cause_confirmed"])
        self.assertFalse(data["vehicle_connection_approved"])
