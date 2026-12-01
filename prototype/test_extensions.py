import unittest
from offline_extensions import *
class Extensions(unittest.TestCase):
    def test_history(self):
        s=dict.fromkeys(COUNTERS,0); m={'history_complete':True,'status_history':[s],'status_last':s}
        self.assertTrue(history_verified(m)); m['status_history'].insert(0,dict(s,dropped_samples=1)); self.assertFalse(history_verified(m))
    def test_missing(self): self.assertFalse(history_verified(None))
    def test_virtual(self):
        e=VirtualECU(['121','111']); self.assertRaises(RuntimeError,e.read); e.connect('A2'); self.assertEqual(e.read()['code'],'121'); self.assertEqual(e.read()['code'],'111'); self.assertEqual(e.read()['code'],'121'); e.disconnect(); self.assertRaises(RuntimeError,e.read)
    def test_queue(self):
        q=CaptureQueue(1); r={'x':1}; self.assertTrue(q.push(r)); r['x']=2; self.assertFalse(q.push(r)); self.assertEqual(q.pop(),{'x':1}); self.assertEqual(q.dropped,1); self.assertIsNone(q.pop())
    def test_synthetic(self): self.assertEqual(len(synthetic_edges()),348)
    def test_gate(self): self.assertIsNone(analyze_session({'edges':synthetic_edges(),'tick_us':4,'ppr':60,'pattern_verified':True})['timing']['rpm'])
