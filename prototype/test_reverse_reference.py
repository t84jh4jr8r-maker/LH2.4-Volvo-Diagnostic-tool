import unittest
from reverse_reference import *
from rom_reference import *
class ReverseTests(unittest.TestCase):
    def test_pin(self):
        self.assertIsNone(pin_reference(30)['observed_levels_v'])
        self.assertEqual(pin_reference(30, [1, 5])['observed_levels_v'], [1, 5])
    def test_unknown(self):self.assertIsNone(pin_reference(True)['observation'])
    def test_hysteresis(self):self.assertEqual([x['rich_candidates'] for x in lambda_model([(0,.7),(1,.55),(2,.4)],10)['samples']],[[True,True],[True,False],[False,False]])
    def test_gap(self):self.assertEqual(lambda_model([(0,.7),(20,.6)],10)['samples'][-1]['rich_candidates'],[None,None])
    def test_invalid(self):self.assertEqual(lambda_model([(0,.7),(1,float('nan'))],10)['samples'][-1]['rich_candidates'],[None,None])
    def test_order(self):
        with self.assertRaises(ValueError):lambda_model([(1,.5),(1,.6)],10)
    def test_pump(self):self.assertEqual(pump_timing(0,100,200,1000200)['off_delay_us'],1000000)
    def test_pump_reverse(self):self.assertIsNone(pump_timing(100,0)['on_delay_us'])
    def test_rom(self):self.assertFalse(inspect_rom(bytes(32768))['identity_verified'])
    def test_size(self):
        with self.assertRaises(ValueError):inspect_rom(b'')
    def test_diff(self):
        a = bytes(32768)
        b = bytearray(a)
        b[5] = 1
        report = compare_roms(a, bytes(b), {'synthetic': 5})
        self.assertEqual(report['candidate_differences'], ['synthetic'])
        self.assertEqual(report['different_bytes'], 1)
        self.assertFalse(report['b']['identity_verified'])
    def test_bad_offset(self):
        with self.assertRaises(ValueError):
            inspect_rom(bytes(32768), {'out_of_range': 32768})
    def test_integration(self):self.assertFalse(analyze({})['vehicle_connection_allowed'])
