import json
import math
import unittest

from component_iac import fan_event, iac_checks, iac_fault_candidates, iac_opening_reference, iac_rl_reference, pwm_capture


PART = "0 280 140 516"


def capture(rows, max_interval_us=100, **overrides):
    return {
        "samples": rows, "max_interval_us": max_interval_us, "calibration_verified": True,
        "capture_integrity_verified": True, "reference_verified": True, "simultaneous_verified": True,
        **overrides,
    }


def pwm(period=10240, on_time=4096, step=40):
    rows = [
        {"t_us": t, "lh33_v": 0.4 if t % period < on_time else 13.2}
        for t in range(0, 7 * period, step)
    ]
    return capture(rows, max_interval_us=step, low_v=2, high_v=8)


def fan(states=(0, 0, 0, 0, 1, 1, 1, 1), **overrides):
    rows = [
        {"t_us": 100 * i, "iac_supply_v": 14 - state, "rpm": 800 - 50 * state,
         "fan_on": state, "iac_duty_pct": 40}
        for i, state in enumerate(states)
    ]
    return capture(rows, **{"fan_state_independently_verified": True, **overrides})


class TestIACCapture(unittest.TestCase):
    def test_pwm_measured_frequency_duty_and_capture_only_status(self):
        record = pwm()
        original = json.loads(json.dumps(record))
        out = pwm_capture(record)
        self.assertEqual(out["status"], "QUALIFIED_CAPTURE_ONLY")
        self.assertAlmostEqual(out["frequency_hz"], 97.65625)
        self.assertAlmostEqual(out["active_low_duty_pct"], 40, delta=0.5)
        self.assertEqual(out["edge_quantization_bound_us"], 40)
        self.assertEqual(record, original)
        for key in ("aliasing_excluded", "frequency_is_oem_pass_fail", "peak_is_clamp_rating",
                    "vehicle_connection_approved", "cause_confirmed"):
            self.assertIs(out[key], False)

    def test_formula_candidate_does_not_filter_an_observed_frequency(self):
        out = pwm_capture(pwm(period=8000, on_time=4000))
        self.assertEqual(out["status"], "QUALIFIED_CAPTURE_ONLY")
        self.assertEqual(out["frequency_hz"], 125)
        self.assertEqual(out["frequency_candidate_hz"], 97.65625)

    def test_missing_or_clipped_samples_and_unverified_record_abstain(self):
        records = [pwm(), pwm(), pwm(), pwm()]
        del records[0]["samples"][5:10]
        records[1]["samples"][5]["clipped"] = True
        records[2]["capture_integrity_verified"] = False
        records[3]["simultaneous_verified"] = False
        for record in records:
            out = pwm_capture(record)
            self.assertEqual(out["status"], "NOT_TESTED")
            self.assertIsNone(out["frequency_hz"])
        self.assertIn("SAMPLE_GAP", pwm_capture(records[0])["issues"])

    def test_short_or_undersampled_cycles_cannot_report_frequency(self):
        for record in (pwm(step=1000), pwm(on_time=60), pwm(on_time=0)):
            with self.subTest(record=record["max_interval_us"]):
                self.assertEqual(pwm_capture(record)["status"], "NOT_TESTED")
                self.assertIsNone(pwm_capture(record)["active_low_duty_pct"])

    def test_dense_hysteresis_band_samples_do_not_count_as_confirmed_low(self):
        record = pwm()
        for row in record["samples"]:
            if row["lh33_v"] < 2 and row["t_us"] % 10240 >= 80:
                row["lh33_v"] = 5
        out = pwm_capture(record)
        self.assertGreaterEqual(out["complete_cycles"], 3)
        self.assertIn("INSUFFICIENT_TIME_RESOLUTION", out["issues"])
        self.assertIsNone(out["frequency_hz"])

    def test_single_underresolved_cycle_is_not_discarded_to_call_capture_good(self):
        record = pwm()
        for row in record["samples"]:
            if 3 * 10240 + 80 <= row["t_us"] < 3 * 10240 + 4096:
                row["lh33_v"] = 5
        self.assertEqual(pwm_capture(record)["status"], "NOT_TESTED")

    def test_time_reversal_and_bad_threshold_are_rejected(self):
        record = pwm()
        record["samples"][1]["t_us"] = 0
        with self.assertRaises(ValueError):
            pwm_capture(record)
        with self.assertRaises(ValueError):
            pwm_capture({**pwm(), "low_v": 8})


class TestIACReferences(unittest.TestCase):
    def test_coil_and_current_references_never_create_fault_predictions(self):
        out = iac_checks({"part": PART, "resistance_ohm": 8, "isolated": True, "current_a": 0.01, "supply_v": 14})
        coil, current = out["checks"]
        self.assertEqual(coil["nominal_ohm"], 8)
        self.assertIsNone(coil["tolerance_ohm"])
        self.assertEqual(current["reference_a"], 0.12)
        self.assertFalse(current["actual_dtc_predicted"])
        self.assertEqual(out["ideal_dc_current_a"], 1.75)
        self.assertIsNone(out["inductance_h"])
        self.assertIsNone(out["clamp_rating_v"])

    def test_meter_comparison_checks_qualified_historical_conditions_and_uncertainty(self):
        record = {"part": PART, "idle_dmm_v": 8, "voltage_uncertainty_v": 0.1}
        self.assertEqual(iac_checks(record)["checks"][0]["status"], "NOT_TESTED")
        conditions = {
            "warm_idle": True, "meter_verified": True, "conditions_verified": True, "reference_point": "LH33_to_LH5",
        }
        self.assertEqual(iac_checks({**record, **conditions})["checks"][0]["status"], "WITHIN_REFERENCE")
        boundary = iac_checks({**record, **conditions, "idle_dmm_v": 7})["checks"][0]
        self.assertEqual(boundary["status"], "INCONCLUSIVE_BOUNDARY")
        self.assertTrue(boundary["not_pwm_amplitude"])

    def test_vst_sample_count_does_not_assert_pulse_absence_or_equivalence(self):
        c = capture([{"t_us": t, "lh33_v": 12} for t in range(0, 300001, 100)])
        out = iac_checks({"part": PART, "vst_capture": c})["checks"][0]
        self.assertEqual(out["status"], "REFERENCE_ONLY")
        self.assertEqual(out["observed_samples_below_2_5v"], 0)
        self.assertFalse(out["vst_equivalence_verified"])
        self.assertFalse(out["pulse_absence_verified"])
        self.assertTrue(out["reference_condition_conflict"])
        self.assertEqual(iac_checks({"part": PART, "vst_capture": pwm()})["checks"][0]["status"], "NOT_TESTED")

    def test_opening_reports_landmarks_only_in_the_external_context(self):
        record = {"part": PART, "supply_v": 12, "external_bench_reference_only": True}
        unverified = iac_opening_reference({**record, "active_low_duty_pct": 52})
        self.assertEqual(unverified["reason"], "DUTY_CONVENTION_UNVERIFIED")
        self.assertIsNone(unverified["reported_region"])
        record["duty_convention_matches_reference"] = True
        for duty, region in ((15, "EMERGENCY_REGION"), (34, "CLOSED_REGION"),
                             (37, "REOPENING_REGION"), (52, "OPENING_REGION"), (41, None), (99, None)):
            with self.subTest(duty=duty):
                out = iac_opening_reference({**record, "active_low_duty_pct": duty})
                self.assertEqual(out["reported_region"], region)
                self.assertIsNone(out["actual_opening_pct"])
                self.assertIsNone(out["actual_airflow"])
                self.assertFalse(out["duty_definition_verified"])
        mismatch = iac_opening_reference({**record, "supply_v": 14, "active_low_duty_pct": 52})
        self.assertEqual(mismatch["status"], "NOT_TESTED")
        self.assertEqual(iac_checks({"part": "0280140510"})["status"], "NOT_TESTED")

    def test_rl_is_an_assumption_only(self):
        out = iac_rl_reference({"resistance_ohm": 8, "assumed_inductance_h": 0.01, "applied_v": 12, "elapsed_us": 1250})
        self.assertEqual(out["status"], "SIMULATED")
        self.assertAlmostEqual(out["modeled_current_a"], 1.5 * (1 - math.exp(-1)))
        self.assertIsNone(out["actual_inductance_h"])
        self.assertIsNone(out["clamp_rating_v"])


class TestIACObservationContext(unittest.TestCase):
    gates = {"independent_measurements_verified": True, "common_timebase": True, "history_complete": True}

    def test_supply_loss_requires_independent_relay_observations_to_localize(self):
        record = {**self.gates, "supply_ok": False, "rsr_output_ok": True}
        out = iac_fault_candidates(record)
        self.assertEqual(out["candidates"], ["SUPPLY_RELAY_CONNECTOR_OR_WIRING"])
        self.assertIsNone(out["relay_context"]["rsr_output_ok"])
        out = iac_fault_candidates({**record, "relay_context_independently_verified": True})
        self.assertEqual(out["candidates"], ["IAC_FEED_FROM_RELAY_OUTPUT"])
        self.assertFalse(out["cause_confirmed"])

    def test_current_or_movement_candidate_requires_explicit_history_and_observations(self):
        observations = {"supply_ok": True, "ground_ok": True, "command_present": True, "current_response_ok": False}
        self.assertEqual(iac_fault_candidates(observations)["status"], "NOT_TESTED")
        out = iac_fault_candidates({**observations, **self.gates})
        self.assertEqual(out["candidates"], ["COIL_CONNECTOR_DRIVER_OR_WIRING"])
        self.assertFalse(out["cause_confirmed"])

    def test_fan_correlation_requires_separate_state_and_sustained_activation(self):
        out = fan_event(fan())
        self.assertEqual(out["status"], "OBSERVED_CORRELATION_ONLY")
        self.assertEqual(out["fan_event_interval_us"], [300, 400])
        self.assertEqual(out["rpm_drop"], 50)
        self.assertEqual(out["supply_drop_v"], 1)
        self.assertFalse(out["causality_verified"])
        self.assertEqual(fan_event(fan(fan_state_independently_verified=False))["status"], "NOT_TESTED")
        self.assertEqual(fan_event(fan((0, 0, 0, 1, 1, 0, 0, 0)))["status"], "NOT_TESTED")


if __name__ == "__main__":
    unittest.main()
