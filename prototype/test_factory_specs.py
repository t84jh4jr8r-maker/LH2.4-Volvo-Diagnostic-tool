import json
from pathlib import Path
import tempfile
import unittest

from factory_spec_engine import compare, load_specs
from offline_extensions import analyze_session


PROFILE = {"vehicle": "synthetic test"}
SPEC_ID = "test_sensor"
PART = "fixture-01"


def spec_document():
    return {
        "profile": PROFILE,
        "specs": [
            {"id": SPEC_ID, "part": PART, "unit": "ohm", "minimum": 30, "maximum": 50,
             "conditions": {"isolated": True, "temperature_c": 25}, "page": 1},
            {"id": "nominal", "part": PART, "unit": "ohm", "nominal": 40, "conditions": {}},
            {"id": "upper_only", "part": PART, "unit": "A", "maximum": 3, "conditions": {}},
        ],
    }


class Specs(unittest.TestCase):
    def setUp(self):
        self.specs = spec_document()
        self.inspection = {
            "spec_id": SPEC_ID, "value": 40, "unit": "ohm",
            "conditions": {"temperature_c": 25, "isolated": True},
            "profile": PROFILE, "part": PART, "uncertainty": 1,
        }

    def check(self, **overrides):
        return compare(**(self.inspection | overrides), specs=self.specs)["state"]

    def test_inside(self):
        self.assertEqual(self.check(), "WITHIN_REFERENCE")

    def test_outside(self):
        self.assertEqual(self.check(value=60), "OUTSIDE_REFERENCE")

    def test_boundary(self):
        self.assertEqual(self.check(value=30), "INCONCLUSIVE")

    def test_missing_uncertainty(self):
        self.assertEqual(self.check(uncertainty=None), "INCONCLUSIVE")

    def test_wrong_temperature(self):
        self.assertEqual(self.check(conditions={"temperature_c": 80, "isolated": True}), "NOT_TESTED")

    def test_live(self):
        self.assertEqual(self.check(conditions={"temperature_c": 25, "isolated": False}), "NOT_TESTED")

    def test_wrong_part(self):
        self.assertEqual(self.check(part="other"), "NOT_TESTED")

    def test_wrong_profile(self):
        self.assertEqual(self.check(profile={}), "NOT_TESTED")

    def test_wrong_unit(self):
        self.assertEqual(self.check(unit="V"), "INCONCLUSIVE")

    def test_invalid_measurement(self):
        for value in (True, float("nan"), float("inf"), -1, None):
            self.assertEqual(self.check(value=value), "INCONCLUSIVE")

    def test_nominal(self):
        self.assertEqual(self.check(spec_id="nominal", value=30, conditions={}), "REFERENCE_ONLY")

    def test_upper_only(self):
        self.assertEqual(self.check(spec_id="upper_only", unit="A", value=5), "OUTSIDE_REFERENCE")

    def test_dataset_loads_only_from_explicit_path(self):
        report = analyze_session({"inspections": [self.inspection]})
        self.assertEqual(report["factory"][0]["reason"], "REFERENCE_NOT_PROVIDED")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "specs.json"
            path.write_text(json.dumps(self.specs), encoding="utf-8")
            self.assertEqual(load_specs(path), self.specs)
            report = analyze_session({"inspections": [self.inspection]}, specs=load_specs(path))
            self.assertEqual(report["factory"][0]["state"], "WITHIN_REFERENCE")
            self.specs["specs"].append(self.specs["specs"][0])
            path.write_text(json.dumps(self.specs), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_specs(path)
