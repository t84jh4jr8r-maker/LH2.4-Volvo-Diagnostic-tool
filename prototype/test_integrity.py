import unittest
from types import SimpleNamespace as S
from volvo940_integrity import inspect_crank, gate_crank

def samples(*ts): return [S(timestamp_us=t,valid=True) for t in ts]
class Tests(unittest.TestCase):
    def test_clean(self): self.assertTrue(inspect_crank(samples(1,2,3)).rpm_allowed)
    def test_duplicate(self): self.assertFalse(inspect_crank(samples(1,1)).rpm_allowed)
    def test_reverse(self): self.assertFalse(inspect_crank(samples(2,1)).rpm_allowed)
    def test_invalid(self): self.assertFalse(inspect_crank(samples(True)).rpm_allowed)
    def test_loss(self): self.assertFalse(inspect_crank(samples(1),{'stream':{'frames_lost':1}}).rpm_allowed)
    def test_malformed(self): self.assertFalse(inspect_crank(samples(1),{'stream':{'frames_lost':True}}).rpm_allowed)
    def test_rejected(self): self.assertFalse(inspect_crank(samples(1),load_quality={'rejected_row_count':21}).rpm_allowed)
    def test_sorted(self): self.assertFalse(inspect_crank(samples(1,2),load_quality={'out_of_order_rows':{'CRANK_EDGE':1}}).rpm_allowed)
    def test_restart(self): self.assertFalse(inspect_crank(samples(1),{'restarts':[1]}).rpm_allowed)
    def test_gap(self): self.assertIsNone(gate_crank({'estimated_rpm':1000,'capture_gap_count':1},inspect_crank(samples(1)))['estimated_rpm'])
    def test_gate(self):
        original={'estimated_rpm':1000,'rpm_series':[(1,1000)]}
        result=gate_crank(original,inspect_crank(samples(1,1)))
        self.assertEqual(result['rpm_series'],[]); self.assertEqual(original['estimated_rpm'],1000)
if __name__=='__main__': unittest.main()
