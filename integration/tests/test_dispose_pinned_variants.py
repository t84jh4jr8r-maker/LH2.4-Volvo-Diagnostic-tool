import sys
from pathlib import Path
import json
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import dispose_pinned_variants as d

def raw(o):
    return json.dumps(o).encode()

class DispositionTests(unittest.TestCase):
    def test_audit_not_core(self):
        a={"document":{"id":"TP","pdf_sha256":"x","printed_page":34},"record_id":"R1","status":{"topology_approved":False},"nets":[{"wire":"GR"}]}
        b=dict(a,record_id="R2",deferred_reaudit=[{"id":"D1"}])
        p=d.classify_pair("research/tp3904202/pages/p034.json",raw(a),raw(b))
        self.assertEqual(p["kind"],"PAGE_AUDIT_FIELDS_ONLY")
        self.assertEqual(p["core_fields_changed"],[])
        b["nets"]=[{"wire":"SB"}]
        self.assertEqual(d.classify_pair("research/tp3904202/pages/p034.json",raw(a),raw(b))["kind"],"PAGE_CORE_VARIATION")
    def test_safety_not_hidden(self):
        a={"document":{"id":"TP","pdf_sha256":"x","printed_page":34},"record_id":"R1","status":{"topology_approved":False}}
        b=dict(a,status={"topology_approved":True})
        self.assertFalse(d.classify_pair("research/tp3904202/pages/p034.json",raw(a),raw(b))["safety_fields_equal"])
    def test_source_identity(self):
        a={"document":{"id":"TP","pdf_sha256":"x","printed_page":34},"record_id":"R1","status":{}}
        b=dict(a,document=dict(a["document"],pdf_sha256="y"))
        self.assertEqual(d.classify_pair("research/tp3904202/pages/p034.json",raw(a),raw(b))["kind"],"PAGE_IDENTITY_OR_SCHEMA_REVIEW")
    def test_spec_superset(self):
        a={"id":"ect","records":[{"id":"a","value":5}]}
        b={"id":"ect","records":[*a["records"],{"id":"b","value":6}]}
        self.assertEqual(d.classify_pair("specifications/ect.json",raw(a),raw(b))["kind"],"SPEC_ADDITIVE_CANDIDATE")
        b["records"][0]={"id":"a","value":4}
        self.assertEqual(d.classify_pair("specifications/ect.json",raw(a),raw(b))["kind"],"SPEC_RECORD_VARIATION")
    def test_code_symbols(self):
        p=d.classify_pair("test.py",b"import os\ndef a(): return 1\n",b"import sys\ndef a(): return 2\ndef b(): pass\n")
        self.assertEqual(p["changed_symbols"],["a"])
        self.assertEqual(p["added_symbols"],["b"])
        self.assertTrue(p["module_statements_changed"])
    def test_no_duplicate_id_alignment(self):
        self.assertIsNone(d.keyed_records({"id":"x","records":[{"id":"a"},{"id":"a"}]}))

if __name__=="__main__":
    unittest.main()
