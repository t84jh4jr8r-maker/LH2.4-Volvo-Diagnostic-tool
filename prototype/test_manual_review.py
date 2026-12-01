import unittest
from manual_review import *
class Review(unittest.TestCase):
 def test_branch(self): self.assertEqual(branch('D3','low_slow_rise')['candidates'],['filter','strainer','fuel_lines'])
 def test_unknown(self): self.assertEqual(branch('D3','bad')['status'],'NOT_TESTED')
 def test_tracking(self): self.assertTrue(regulator_tracking(50,50,1)['compatible'])
 def test_tracking_bad(self): self.assertFalse(regulator_tracking(30,50,1)['compatible'])
 def test_tracking_invalid(self): self.assertEqual(regulator_tracking(0,0,1)['status'],'NOT_TESTED')
 def test_replay(self):
  r=replay([{'timestamp_us':0,'inputs':{'rpm':775,'temp_c':80}},{'timestamp_us':1,'inputs':{'rpm':775,'temp_c':80,'rpm_signal':False,'amm_ok':False}}]); self.assertEqual(r['frames'][1]['injections_per_rev'],0);self.assertTrue(r['frames'][1]['limp_home_candidate'])
 def test_reverse(self):
  with self.assertRaises(ValueError):replay([{'timestamp_us':0,'inputs':{'rpm':0,'temp_c':20}}]*2)
 def test_voltage(self):
  s=[[t,12 if any(a<=t<b for a,b in [(100,200),(3200,3300),(6300,6400)]) else 0] for t in range(0,6501,10)]
  k=dict(low_v=2,high_v=8,max_gap_us=10,active_low=False,continuity=True,complete=True,pulse_min_us=80,pulse_max_us=120,intra_min_us=80,intra_max_us=120,group_min_us=2980,group_max_us=3020)
  self.assertEqual(decode_voltage(s,**k)['code'],'111'); self.assertIsNone(decode_voltage(s[:20]+s[21:],**k)['code'])
 def test_integration(self):
  from offline_extensions import analyze_session
  self.assertIn('manual_review',analyze_session({}))
