import unittest
from manual31361 import *
class ManualTests(unittest.TestCase):
    def test_dtc(self): self.assertEqual(len(DTC),18)
    def test_mode(self): self.assertEqual(decode_groups([1,2,4],2)['description'],'Gear selector')
    def test_bad_groups(self):
        with self.assertRaises(ValueError): decode_groups([True,2,3])
    def test_mode3(self):
        with self.assertRaises(ValueError): reference('111',3)
    def test_scan(self): self.assertEqual(scan_codes(['121','123','131','121'])['status'],'COMPLETE_REFERENCE')
    def test_full(self): self.assertTrue(scan_codes(['121','123','131'])['memory_may_be_full'])
    def test_inconsistent(self): self.assertEqual(scan_codes(['111','121'])['status'],'INCONSISTENT')
    def test_injector(self): self.assertEqual(injector_candidates(8,.1,15,17,True)['candidates'],[2])
    def test_isolation(self): self.assertEqual(injector_candidates(4,.1,15,17)['status'],'NOT_TESTED')
    def test_burnoff(self): self.assertEqual(burnoff(0,4000000,5000000,80,2100,True)['duration_s'],1)
    def test_cold(self): self.assertEqual(burnoff(0,4,5,60,2100,True)['status'],'NOT_TESTED')
    def test_stall(self): self.assertEqual(stall_order({'rpm':100,'pump':105},True,3)['status'],'INCONCLUSIVE')
    def test_stall_order(self): self.assertEqual(stall_order({'rpm':100,'pump':120},True,3)['first_candidates'],['rpm'])
    def test_virtual(self): self.assertEqual(virtual_expectations('CRANKING')['injections_per_rev'],2)
    def test_reference_gate(self): self.assertEqual(reference('121')['target_applicability'],'UNVERIFIED')
    def test_integration(self): self.assertTrue(analyze_manual({'manual_checks':['E17']})['reference_only'])
