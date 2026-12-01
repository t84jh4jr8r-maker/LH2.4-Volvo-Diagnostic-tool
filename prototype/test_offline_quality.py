import unittest
from offline_quality import *
from integrated import dashboard, engine_state
class QualityTests(unittest.TestCase):
    def test_missing(self): self.assertFalse(continuity({}))
    def test_idle_gate(self): self.assertIsNone(idle_metrics([775]*3,True,False)['cv'])
    def test_idle_observation(self): self.assertEqual(idle_metrics([775]*3,True,True)['cv'],0)
    def test_idle_short(self): self.assertEqual(idle_metrics([775],True,True)['status'],'NOT_TESTED')
    def test_pulse(self): self.assertEqual(pulse_width(10,20,True),10)
    def test_pulse_unverified(self): self.assertIsNone(pulse_width(10,20))
    def test_pulse_reverse(self): self.assertIsNone(pulse_width(20,10,True))
    def test_jitter(self): self.assertEqual(jitter_metrics([0,100,200],[0,101,200])['interval_error_rms_us'],1)
    def test_jitter_reverse(self): self.assertIsNone(jitter_metrics([0,100,200],[0,101,100]))
    def test_dashboard_reverse(self):
        with self.assertRaises(ValueError): list(dashboard([{'timestamp_us':10},{'timestamp_us':9}]))
    def test_bool_rpm(self): self.assertEqual(engine_state(False,False),'UNKNOWN')
