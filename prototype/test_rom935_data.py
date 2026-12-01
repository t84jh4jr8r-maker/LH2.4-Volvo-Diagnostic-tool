import unittest

from offline_extensions import analyze_session
from rom935_data import amm_index, analyze, read_tables
from rom_reference import ROM_SIZE


class ROM935(unittest.TestCase):
    def setUp(self):
        self.offsets = {"amm": 0, "amm_boundaries": 256, "idle_pn": 1000, "voltage_raw": 2000}
        data = bytearray(ROM_SIZE)
        data[:256] = bytes([5] * 256)
        data[256:258] = bytes((25, 140))
        data[1000:1007] = bytes(range(1, 8))
        data[2000:2002] = bytes((1, 5))
        self.image = bytes(data)

    def test_tables_from_caller_image(self):
        self.assertEqual(len(read_tables(self.image, self.offsets)["amm"]), 256)

    def test_candidate_idle(self):
        result = analyze({}, self.image, self.offsets)
        self.assertEqual(result["idle_rpm_by_index"]["idle_pn"], [25, 50, 75, 100, 125, 150, 175])

    def test_amm_boundary_inclusivity(self):
        for index, candidate in ((25, 5), (26, 20), (140, 20), (141, 80)):
            result = analyze({"rom935_adc_index": index}, self.image, self.offsets)
            self.assertEqual(result["amm_candidate"]["scaled_candidate"], candidate)
            self.assertFalse(result["amm_candidate"]["boundary_semantics_verified"])

    def test_invalid_index(self):
        for index in (-1, 256, True, 1.5):
            with self.assertRaises(ValueError):
                amm_index(index, bytes(256), (25, 140))

    def test_invalid_boundaries(self):
        with self.assertRaises(ValueError):
            amm_index(1, bytes(256), (140, 25))

    def test_table_span(self):
        with self.assertRaises(ValueError):
            read_tables(self.image, {"amm": ROM_SIZE - 255})

    def test_word_order(self):
        result = analyze({}, self.image, self.offsets)
        self.assertEqual(result["voltage_words_big_endian_candidate"], [261] + [0] * 8)

    def test_integration(self):
        default = analyze_session({})["rom935_reference"]
        self.assertEqual(default["status"], "REFERENCE_NOT_PROVIDED")
        result = analyze_session({}, rom=self.image, rom_offsets=self.offsets)["rom935_reference"]
        self.assertEqual(result["status"], "REFERENCE_ONLY")
        self.assertFalse(result["vehicle_verified"])
        self.assertFalse(result["identity_verified"])
        self.assertIsNone(result["amm_candidate"])
