import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from document_path_catalogue import classify,locator,printed_range_matches
from build_reference_baseline import resolve,ptr

class DocumentPaths(unittest.TestCase):
    def test_local_not_global(self):
        a=locator("J_START_REQUEST")
        self.assertEqual(a["kind"],"PAGE_LOCAL_LABEL")
        self.assertIsNone(a["component"])
    def test_ground_without_pin(self):
        self.assertEqual(locator("31/4")["kind"],"COMPONENT_WITHOUT_TERMINAL")
    def test_qualifier_preserved(self):
        a=locator("3/1:30_A")
        self.assertEqual(a["raw"],"3/1:30_A")
        self.assertEqual(a["kind"],"QUALIFIED_DOCUMENT_LABEL")
    def test_ordered_tokens_not_synthetic_edges(self):
        v=["6/26 D+","R","C51:4","C2:22","J_DPLUS","D1:4","4/40 A:8"]
        self.assertEqual(classify(v),("ORDERED_SOURCE_TOKENS",None,None))
    def test_ambiguous_connector(self):
        self.assertEqual(classify(["J_AC","GN-R","unnamed clutch connector1"])[0],"OPAQUE_ENDPOINT_PAIR")
        self.assertIsNone(locator("C154 raw3/1"))
    def test_exact_pair(self):
        k,a,b=classify({"a":"C1:1","b":"31/4","wire":"SB"})
        self.assertEqual(k,"ENDPOINT_PAIR")
        self.assertEqual(b["kind"],"COMPONENT_WITHOUT_TERMINAL")
    def test_pointer_escape(self):
        v={"5/1A":{"pins":{"1":"R"}}}
        self.assertEqual(resolve(v,ptr("5/1A","pins","1")),"R")
    def test_no_alias(self):
        self.assertNotEqual(locator("C55:08"),locator("C55:8"))
        self.assertIsNone(locator("5/1A"))
    def test_printed_range_is_not_alias(self):
        p={"id":"11/1-26","label":"Fuses"}
        self.assertTrue(printed_range_matches(p,"11/1"))
        self.assertTrue(printed_range_matches(p,"11/26"))
        self.assertFalse(printed_range_matches(p,"11/27"))
        self.assertFalse(printed_range_matches(p,"11/01"))
        self.assertFalse(printed_range_matches({"id":"11/1"},"11/1"))
    def test_named_internal_scope(self):
        self.assertEqual(locator("K_HIGH:NC",28)["kind"],"PAGE_LOCAL_LABEL")
        self.assertIsNone(locator("K_HIGH:NC",40))
        self.assertEqual(locator("D_CHARGE:anode",40)["kind"],"PAGE_LOCAL_LABEL")
        self.assertIsNone(locator("D_CHARGE:anode",28))
if __name__=="__main__":unittest.main()
