import math
import unittest
from research.tps.tps_diagnostics import classify, observe, loading_drop_v
from research.tps.audit_rom import SIZE, summarize, read_image, git_blob_sha
from pathlib import Path
from tempfile import TemporaryDirectory

class TPSResearchTests(unittest.TestCase):
    def test_reference_states(self):
        for v, expected in [(0, "CLOSED_REFERENCE"), (12, "OPEN_REFERENCE"),
                            (1.2, "INDETERMINATE"), (None, "UNKNOWN"),
                            (math.nan, "UNKNOWN"), (True, "UNKNOWN"),
                            (-1, "UNKNOWN")]:
            self.assertEqual(classify(v), expected)
    def test_uncertainty(self):
        self.assertEqual(classify(1.19, uncertainty_v=.02), "INDETERMINATE")
        with self.assertRaises(ValueError):
            classify(0, uncertainty_v=-1)
    def test_shared_net(self):
        self.assertEqual(observe(0, 12)["comparison"], "NOT_EVALUABLE")
        self.assertEqual(observe(0, 12, comparable=True)["comparison"], "MISMATCH_CANDIDATE")
        self.assertEqual(observe(0, 0, comparable=True)["comparison"], "AGREE")
        self.assertEqual(observe(None, 0, comparable=True)["comparison"], "NOT_EVALUABLE")
    def test_wot_policy(self):
        result = observe(0, 0, wot_v=12, comparable=True)
        self.assertFalse(result["wot_missing_fault_enabled"])
        self.assertFalse(result["hardware_connection_approved"])
        with self.assertRaises(ValueError):
            observe(profile="B230FT")
    def test_loading(self):
        self.assertAlmostEqual(loading_drop_v(16, 15000, 1e7), .04785643)
        self.assertGreater(loading_drop_v(16, 15000, 1e7, 2),
                           loading_drop_v(16, 15000, 1e7, 1))
        with self.assertRaises(ValueError):
            loading_drop_v(16, 3000, 0)
    def test_rom_synthetic(self):
        a = bytearray(SIZE)
        b = bytearray(a)
        b[0x37F9] = 1
        self.assertEqual(summarize(a,b)["different_byte_count"], 1)
        self.assertFalse(summarize(a,b)["both_flag_zero"])
        self.assertFalse(summarize(a,b)["vehicle_verified"])
    def test_identity_gate(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "test.bin"
            data = bytes(SIZE)
            p.write_bytes(data)
            self.assertEqual(read_image(p, git_blob_sha(data)), data)
            with self.assertRaises(ValueError):
                read_image(p, "0"*40)
