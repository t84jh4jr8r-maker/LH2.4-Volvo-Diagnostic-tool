"""Isolated, optional research suite. Run with python -m unittest research.rsr.test_research."""
from copy import deepcopy
from ctypes.util import find_library
import unittest
from unittest import SkipTest
from unittest.mock import patch

try:
    from research.rsr.experiment import digitize
    from research.rsr.spice import Fixture, Simulator, netlist
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    raise SkipTest("offline SPICE research requires NumPy") from exc
from research.rsr.inspect_capture import render
from research.rsr.waveform import CHANNELS, POSSIBLE_SUPPLY_DROP, SUPPLY_DROP, analyze, checksum, event_order


class ResearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if find_library("ngspice") is None:
            raise SkipTest("offline SPICE research requires libngspice")
        cls.sim = Simulator()
        cls.base = cls.capture()

    @classmethod
    def capture(cls, top="na", fault="normal", defect=None, *, series_r=1.5):
        vectors = cls.sim.run(netlist(Fixture(topology=top, fault=fault, series_r=series_r)))
        return digitize(vectors,top,13,defect)

    def test_partial_observation(self):
        for ch in ("lh18","lh20","lh17"):
            raw = deepcopy(self.base)
            raw["header"]["signature_verified"] = True
            self.assertEqual(analyze(raw)["status"],"INSUFFICIENT_DATA")
            del raw["header"]["signature_verified"]
            row = raw["frames"][25]
            row[3] ^= 1<<CHANNELS.index(ch)
            row[-1] = checksum(row)
            self.assertEqual(analyze(raw)["status"],"INSUFFICIENT_DATA")

    def test_frame_integrity(self):
        for defect in ("gap","long_gap","clock_reset","clipping","crc","profile_mismatch"):
            with self.subTest(defect=defect):
                self.assertEqual(analyze(self.capture(defect=defect))["status"],"INSUFFICIENT_DATA")
        for index in (0,-1):
            raw = deepcopy(self.base)
            del raw["frames"][index]
            self.assertEqual(analyze(raw)["status"],"INSUFFICIENT_DATA")

    def test_calibration_and_identity(self):
        for key,value in [("live_enabled",True),("profile","LH24_NA"),("unit","mV"),
                          ("evidence","VEHICLE_VERIFIED"),("rate_hz",10)]:
            raw = deepcopy(self.base)
            raw["header"][key] = value
            self.assertEqual(analyze(raw)["status"],"INSUFFICIENT_DATA")

    def test_multiple_findings_and_window_bounds(self):
        r = analyze(self.capture(fault="multiple"))
        self.assertEqual({e["kind"] for e in r["findings"]},
                         {"pump_control_voltage_high","load_correlated_supply_drop"})
        for pulse in r["pulses"]:
            self.assertLess(pulse["on_us"],pulse["off_us"])
            a,b = pulse["buffer_seq"]
            self.assertTrue(0<=a<b<len(self.base["frames"]))

    def test_na_series_faults(self):
        for cause in ("contact_r","socket_r","wire_r"):
            obj = analyze(self.capture(fault=cause))
            self.assertEqual({x["kind"] for x in obj["findings"]},{"load_correlated_supply_drop"})

    def test_small_repeated_sag_is_reported_as_a_candidate(self):
        capture = self.capture(fault="contact_r", series_r=0.15)
        report = analyze(capture)
        self.assertEqual(report["status"], "FIXTURE_WINDOW_EVALUATED")
        self.assertFalse(report["live_enabled"])
        self.assertGreaterEqual(len(report["findings"]), 3)
        self.assertEqual({entry["kind"] for entry in report["findings"]}, {POSSIBLE_SUPPLY_DROP})
        self.assertIn("전원 경로 추가 확인 후보", render(capture))

    def test_candidate_needs_three_sags_above_floor_that_recover(self):
        pulses = analyze(self.base)["pulses"][:3]
        for sag, residual, expected in (
            (0.30, 0.0, set()),
            (0.31, 0.35, set()),
            (0.31, -0.35, set()),
            (0.31, 0.0, {POSSIBLE_SUPPLY_DROP}),
            (0.81, 0.0, {SUPPLY_DROP}),
        ):
            with self.subTest(sag=sag, residual=residual):
                # The first two pulses qualify even for the original rule.
                qualifying = [dict(pulse, sag_v=0.85, recovery_residual_v=0.0) for pulse in pulses[:2]]
                trial = [*qualifying, dict(pulses[2], sag_v=sag, recovery_residual_v=residual)]
                with patch(f"{__package__}.waveform.features", return_value=([1, 2, 3], trial)):
                    report = analyze(self.base)
                self.assertEqual({entry["kind"] for entry in report["findings"]}, expected)

    def test_supply_loss_with_missing_injection(self):
        for cause in ("contact_open","coil_open","lh9_open"):
            obj = analyze(self.capture(fault=cause))
            self.assertIn("lh9_low_with_lh21_low",{x["kind"] for x in obj["findings"]})

    def test_shutdown_and_observation_limits(self):
        for f in ("no_rotation","fuel_cut","driver_open","key_off","welded","ecu_reset","ground_shift"):
            with self.subTest(fault=f):
                obj = analyze(self.capture(fault=f))
                self.assertEqual(obj["status"],"INSUFFICIENT_DATA")
                self.assertNotIn("load_correlated_supply_drop",{x["kind"] for x in obj["findings"]})

    def test_pump_contact_is_not_observed(self):
        a = analyze(self.capture(fault="pump_open"))
        self.assertEqual(a["findings"],analyze(self.base)["findings"])

    def test_common_source_sag(self):
        a = analyze(self.capture(fault="common_sag"))
        self.assertEqual(a["findings"],[])

    def test_turbo_stays_locked(self):
        for cause in ("contact_r","feed_open","ballast_common_open"):
            obj = analyze(self.capture("turbo",cause))
            self.assertEqual(obj["reason"],"turbo_rsr_inference_locked")
            self.assertTrue({SUPPLY_DROP, POSSIBLE_SUPPLY_DROP}.isdisjoint(
                entry["kind"] for entry in obj["findings"]
            ))

    def test_tied_edges(self):
        self.assertEqual(event_order(100,100),"overlap")
        self.assertEqual(event_order(100,212),"overlap")
        self.assertEqual(event_order(100,213),"first_before_second")
        self.assertEqual(event_order(213,100),"second_before_first")

    def test_input_has_no_hidden_truth(self):
        capture = self.capture()
        self.assertEqual(set(capture),{"header","frames"})
        self.assertEqual(tuple(ch["id"] for ch in capture["header"]["channels"]),CHANNELS)
        self.assertTrue(all(len(row)==7 and len(row[5])==8 for row in capture["frames"]))
        obj = analyze(capture)
        capture["fault"] = "contact_open"
        self.assertEqual(analyze(capture),obj)
