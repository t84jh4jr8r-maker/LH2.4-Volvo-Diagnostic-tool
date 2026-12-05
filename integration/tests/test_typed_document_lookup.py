import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from typed_document_lookup import endpoint, strict_id, mentions, make_terminal, exact_edge, lookup

class TypedLookupTest(unittest.TestCase):
    def test_identity_literal(self):
        self.assertEqual(strict_id("4/23"),"4/23")
        self.assertEqual(strict_id("C55"),"C55")
        self.assertIsNone(strict_id("C55:8"))
        self.assertIsNone(strict_id("C055 ")) 
    def test_keep_connector_and_block_separate(self):
        self.assertEqual(endpoint("4/40 B:6"),{"component":"4/40","block":"B","terminal":"6","raw":"4/40 B:6"})
        self.assertNotEqual(endpoint("4/40 B:6"),endpoint("4/40 A:6"))
        self.assertNotEqual(endpoint("C55:08"),endpoint("C55:8"))
    def test_no_chain_or_alias_conversion(self):
        self.assertIsNone(endpoint("C55:8 → C105"))
        self.assertIsNone(endpoint("LH30"))
        self.assertIsNone(endpoint("C55:8 or C55:4"))
        self.assertIsNone(make_terminal(None,8))
        self.assertIsNone(make_terminal("C55",True))
    def test_mention_not_identity(self):
        self.assertEqual(mentions({"finding":"C55:8 not verified; C105 alternative"}),{"C55","C105"})
        self.assertEqual(mentions("C55 and C555"),{"C55","C555"})
    def test_explicit_edge_only(self):
        a,b,w=exact_edge({"a":"C1:2","b":"4/23:1","wire":"BL"})
        self.assertEqual((a["raw"],b["raw"],w),("C1:2","4/23:1","BL"))
        self.assertEqual(exact_edge({"trace":"C1:2 → 4/23:1"}),(None,None,None))
    def test_lookup_no_fuzzy_alias(self):
        data={"identifier_index":{"C55":{"identity":["a"],"mention":[],"terminal":[]}},
              "terminal_index":{"C55:8":[{"context":"NA"},{"context":"TURBO"}]}}
        self.assertEqual(lookup(data,"component","C55")["identity"],["a"])
        self.assertEqual(len(lookup(data,"terminal","C55:8")),2)
        self.assertEqual(lookup(data,"terminal","C55:08"),[])
        with self.assertRaises(ValueError):lookup(data,"terminal","LH30")
if __name__=="__main__":unittest.main()
