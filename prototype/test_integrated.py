import unittest
from integrated import *
class IntegratedTests(unittest.TestCase):
    def test_unverified(self): self.assertIsNone(timing([Edge(i*1000) for i in range(200)],None,None,4,60)['rpm'])
    def test_pattern(self):
        ts=0; e=[]
        for i in range(300):
            e.append(Edge(ts)); ts+=3000 if i%58==57 else 1000
        self.assertEqual(timing(e,None,None,4,60,True)['rpm'],1000)
    def test_duplicate(self): self.assertIsNone(timing([Edge(1)]*20,None,None,4,60,True)['rpm'])
    def test_negative_angle(self): self.assertEqual(ignition(-5,1000,True,True)['spark_advance_deg'],-5)
    def test_no_sync(self): self.assertIsNone(ignition(12,1000,False,True)['spark_advance_deg'])
    def test_unknown(self): self.assertEqual(engine_state(None),'UNKNOWN')
    def test_dtc(self): self.assertFalse(dtc('A6','214')['support_verified'])
    def test_dashboard(self):
        raw=[{'timestamp_us':i*1000} for i in range(300)]; self.assertEqual(len(list(dashboard(raw))),3); self.assertEqual(len(raw),300)
    def test_offline(self): self.assertFalse(run({})['vehicle_connection_allowed'])
