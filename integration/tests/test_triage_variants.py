import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "triage_variants.py"
spec = importlib.util.spec_from_file_location("triage", SCRIPT)
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

class TriageTest(unittest.TestCase):
    def test_json_format_only(self):
        self.assertEqual(list(t.differences(t.parse_json(b'{"b":2,"a":1}'),
                                            t.parse_json(b'{ "a":1, "b":2 }'))), [])
    def test_duplicate_keys_rejected(self):
        with self.assertRaises(ValueError):
            t.parse_json(b'{"x":1,"x":2}')
    def test_pin_change(self):
        a = {"pin_records":[{"pin":3,"wire":"SB"},{"pin":2,"wire":"SB"}]}
        b = {"pin_records":[{"pin":3,"wire":"GR"},{"pin":2,"wire":"SB"}]}
        ds = list(t.differences(a,b))
        self.assertEqual(len(ds),1)
        self.assertEqual(ds[0]["pointer"],"/pin_records/@pin=3/wire")
        self.assertEqual(ds[0]["category"],"TECHNICAL_OR_APPLICABILITY")
    def test_status_change(self):
        ds = list(t.differences({"topology_approved":False},{"topology_approved":True}))
        self.assertEqual(ds[0]["category"],"STATUS_OR_SAFETY")
    def test_order_preserved(self):
        a = [{"id":"a"},{"id":"b"}]
        b = list(reversed(a))
        self.assertEqual(list(t.differences(a,b))[0]["kind"],"KEYED_ARRAY_REORDER")
    def test_duplicate_ids_not_aligned(self):
        a = [{"id":"a","wire":"R"},{"id":"a","wire":"SB"}]
        b = list(reversed(a))
        self.assertEqual(list(t.differences(a,b))[0]["pointer"],"")
    def test_missing_not_null(self):
        ds = list(t.differences({},{"value":None}))
        self.assertEqual(ds[0]["before"],{"missing":True})
        self.assertEqual(ds[0]["after"],{"value":None})
    def test_ancestry(self):
        pins = [["a","A"],["b","B"],["c","C"]]
        ancestry = [{"A"},{"A","B"},{"A","C"}]
        self.assertEqual(t.relations([0,2],[1],pins,ancestry),
                         {"DIVERGED":1,"LEFT_ANCESTOR_OF_RIGHT":1})

if __name__ == "__main__":
    unittest.main()
