import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from build_reference_candidates import pick
class ReferenceCandidateTests(unittest.TestCase):
    def test_exact_review_coverage_required(self):
        row={"path":"p","variants":[{"oid":"a"},{"oid":"b"}],"disposition":"MULTIPLE_VARIANTS_RETAIN_REVIEW"}
        m={"reviewed_oids":["a","b"],"candidate_oid":"b","decision":"REFERENCE"}
        self.assertEqual(pick(row,m),("REFERENCE","b"))
        row["variants"].append({"oid":"c"})
        self.assertEqual(pick(row,m),("HOLD_MANUAL_REVIEW_PARTIAL_OR_APPLICABILITY",None))
    def test_missing_pin_rejected(self):
        row={"path":"p","variants":[{"oid":"a"},{"oid":"c"}],"disposition":"MULTIPLE_VARIANTS_RETAIN_REVIEW"}
        with self.assertRaises(ValueError):
            pick(row,{"reviewed_oids":["a","b"],"candidate_oid":"b","decision":"REFERENCE"})
    def test_no_automatic_audit_selection(self):
        row={"path":"p","variants":[{"oid":"a"},{"oid":"b"}],"disposition":"PAGE_AUDIT_VARIANTS_RETAIN"}
        self.assertEqual(pick(row,None),("COMMON_CORE_VARIANTS_RETAIN_NO_AUDIT_SELECTION",None))
    def test_hold_applicability(self):
        row={"path":"p","variants":[{"oid":"a"},{"oid":"b"}],"disposition":"MULTIPLE_VARIANTS_RETAIN_REVIEW"}
        self.assertEqual(pick(row,{"reviewed_oids":["a","b"],"candidate_oid":None,"decision":"HOLD"}),("HOLD_MANUAL_REVIEW_PARTIAL_OR_APPLICABILITY",None))
