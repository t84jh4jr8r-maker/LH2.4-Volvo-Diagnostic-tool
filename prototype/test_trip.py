import unittest
from trip_diagnostics import injector,speed,analyze
from virtual_elm import VirtualELM
class TripTests(unittest.TestCase):
    def test_width(self):
        r=injector([(10,0),(20,1),(40,0),(60,1)],0,100,True,True)
        self.assertEqual(r['widths_us'],[10,20]); self.assertEqual(r['duty_pct'],30); self.assertIsNone(r['fuel_lph_estimate'])
    def test_incomplete(self): self.assertEqual(injector([(10,0)],0,100,True,True)['status'],'NOT_TESTED')
    def test_order(self): self.assertEqual(injector([(20,0),(10,1)],0,100,True,True)['status'],'NOT_TESTED')
    def test_loss(self): self.assertEqual(injector([],0,100,False,True)['status'],'NOT_TESTED')
    def test_no_command(self): self.assertFalse(injector([],0,100,True,True)['command_present'])
    def test_fuel(self): self.assertAlmostEqual(injector([(0,0),(50000,1)],0,1000000,True,True,185,4,0)['fuel_lph_estimate'],2.22)
    def test_speed(self): self.assertAlmostEqual(speed([0,100000],0,100000,True,1000,200000)['kmh'],36)
    def test_stale(self): self.assertIsNone(speed([0,100],0,100000,True,1000,200)['kmh'])
    def test_no_cal(self): self.assertIsNone(speed([0,100],0,100,True)['kmh'])
    def test_elm(self): self.assertEqual(VirtualELM().feed('010C\r',{'rpm':775}),['410C0C1C\r>'])
    def test_fragment(self):
        e=VirtualELM(); self.assertEqual(e.feed('01',{}),[]); self.assertEqual(e.feed('05\r',{}),['NO DATA\r>'])
    def test_block(self): self.assertEqual(VirtualELM().feed('04\r',{}),['NO DATA\r>'])
    def test_overflow(self): self.assertEqual(VirtualELM().feed('A'*65+'\r',{}),['?\r>'])
    def test_integration(self): self.assertEqual(analyze({},False)['injector']['status'],'NOT_TESTED')
