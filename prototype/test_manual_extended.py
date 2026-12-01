import unittest
from manual_extended import *
class Extended(unittest.TestCase):
 def test_all_routes(self):
  for c in DTC: self.assertFalse(workflow(c)['vehicle_control_allowed'])
 def test_inputs(self):
  for c in INPUT: self.assertTrue(workflow(c,2)['steps'])
 def test_prechecks(self): self.assertEqual(workflow('121')['next_check'],'B1')
 def test_progress(self): self.assertEqual(workflow('121',observations={'B1':'PASS'})['next_check'],'B2')
 def test_unknown(self): self.assertEqual(workflow('999')['status'],'UNKNOWN_CODE')
 def test_coverage(self): self.assertTrue(all('E'+str(i) in PRECHECKS or 'E'+str(i) in CHECKS for i in range(1,29)))
 def test_decode(self):
  e=[[0,1],[100,0],[3100,1],[3200,0],[3300,1],[3400,0],[6400,1],[6500,0]]
  kw=dict(pulse_min_us=90,pulse_max_us=110,intra_min_us=90,intra_max_us=110,group_min_us=2900,group_max_us=3100,continuity=True,complete=True)
  self.assertEqual(decode_edges(e,**kw)['code'],'121')
  self.assertIsNone(decode_edges(e[:-1],**kw)['code'])
  kw['continuity']=False; self.assertIsNone(decode_edges(e,**kw)['code'])
 def test_rpm_loss(self): self.assertEqual(fault_scenario('rpm_loss')['injections_per_rev'],0)
 def test_amm(self): self.assertTrue(fault_scenario('amm_loss')['limp_home_candidate'])
 def test_decel(self): self.assertIsNone(fault_scenario('decel')['injections_per_rev'])
 def test_cold(self): self.assertEqual(fault_scenario('cold_start')['injections_per_rev'],2)
 def test_no_trim(self): self.assertIsNone(fault_scenario('gear_load')['adaptive_trim'])
