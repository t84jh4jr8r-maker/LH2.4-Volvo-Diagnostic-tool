# Offline analysis regression test plan

Baseline: default branch at `878b62c`. Seven files already exist under `tests/test_*.py`. Reuse the synthetic fixtures in `tests/test_capture_replay.py` and `tests/test_stall_trace.py`. Those suites already exercise nominal replay, recorded loss, timing ties, expected fuel cut and several CPS amplitude cases. The MAF change in `7242815` added `docs/MAF_DIAGNOSIS.md`. The workbook comparison in `research/maf_reference.py` has a separate source-preservation test. No MAF fault threshold is needed for the cases below.

## 1. Replay parsing — extend `tests/test_capture_replay.py`

Exercise `capture_replay.replay` unless the case names the CLI.

| Test to add | Input and expected result |
|---|---|
| `test_cli_rejects_invalid_record_without_partial_output` | Run the file CLI on truncated JSON, a top-level array and a valid envelope with a malformed sample outside the requested window. For each, require exit 1, stderr beginning with `capture replay:`, empty stdout and unchanged input bytes. |
| `test_replay_rejects_coerced_metadata` | Mutate one valid field per case. Use true for sequence, timestamp, trigger or processing delay, 1 for a validity flag, zero for max gap, duplicate expected channel names, or a blank processing version. Require ValueError. Keep a control with a boolean inside sample values, which is valid. |
| `test_zero_width_window_and_gap_threshold` | Samples at 90, 100, 110 µs, consecutive sequence, max gap 10. Window [100,100] selects exactly the middle sample. Window [90,110] has no issues. Change only max gap to 9 and expect TIMESTAMP_GAP and INDETERMINATE. |
| `test_derived_loss_is_visible_with_clean_raw` | Clip one selected derived sample, keeping raw complete. Expect derived INDETERMINATE with CLIPPED, raw and top-level WINDOW_SELECTED, and vehicle_connection_approved false. A consumer using the derived channel must inspect that stream's status. |

## 2. Stall classification — extend `tests/test_stall_trace.py`

Exercise `stall_trace.analyze_stall`. Assert `cause_confirmed is False` throughout.

| Test to add | Input and expected result |
|---|---|
| `test_key_off_requires_verified_capture_history_and_clock` | Start from the existing qualified KEY_OFF fixture. Independently remove history_complete or set common_timebase false. Expect NOT_TESTED, the corresponding capture issue and no candidates, even though the key transition is present. |
| `test_ambiguous_lead_is_independent_of_event_order` | Replay the touching CPS/ground lead fixture with all permutations of the two leads and following EZK17 event. Expect identical lead sets, OVERLAPPING_LEAD_EVENTS and empty candidates in every order. Then separate the leads by one microsecond with the existing qualified CPS context as a positive control. |
| `test_crank_static_rule_requires_explicit_observations` | Start with only EZK power true, ground true and CPS false. Expect exactly crank_input. Independently omit each observation or set it to null. Expect INCONCLUSIVE and no candidates. This catches implicit conversion of unknown evidence to a negative reading. |

## 3. CPS safety validation — add `tests/test_cps_voltage_audit.py`

Call `cps_voltage_audit.audit_capture` directly with synthetic records. Keep existing stall CLI integration tests.

| Test to add | Input and expected result |
|---|---|
| `test_attestations_require_literal_true` | Start with two valid consecutive samples and all four verification flags true. Vary calibration_verified, simultaneous_verified, reference_verified and capture_integrity_verified individually across absent, false, 1 and the string "true". Require UNQUALIFIED_CAPTURE and exactly the affected key in unverified_checks. The positive control yields QUALIFIED_CAPTURE_ONLY. For both, require vehicle_connection_approved and oem_meter_equivalence_verified false and both rating fields null. |
| `test_invalid_middle_sample_breaks_both_intervals` | Three samples at 0, 10 and 20 µs, max interval 20. Set the middle v23 to null, NaN, infinity or an integer too large for float conversion. Expect one invalid row, two gap intervals, zero integrated duration, null AC RMS and UNQUALIFIED_CAPTURE. |
| `test_invalid_time_and_flags_are_rejected` | Independently introduce duplicate or decreasing timestamps, a boolean timestamp, zero or boolean max_interval_us, or string clipped flag. Require ValueError. |
| `test_unrepresentable_voltage_span_is_rejected` | Use v10=0 and v23 values of opposite sign at magnitudes 1e308. Each differential is finite but their span overflows. Require ValueError from audit_capture before a report can be serialized. |

Run from repository root after implementation:

```sh
python -m pytest -q tests/test_capture_replay.py tests/test_stall_trace.py tests/test_cps_voltage_audit.py
python -m pytest -q tests
```

Record the tested commit and pass/fail counts when the cases are implemented. These are host-only checks using synthetic data.

## Implementation and host test record

All eleven test functions above were implemented against base commit `ac29571`.
Python 3.12 and pytest 9.2.0: 97 focused cases passed; 108 passed under
`tests/`. From the repository root, reproduce the full discovery run with:

```sh
python -m pip install -r requirements-dev.txt
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -rs
```

Full discovery: 279 passed, 66 subtests passed, 1 skipped.
The existing offline SPICE research suite reported an import-time skip
(attempted relative import with no known parent package).

Follow-up: pytest initially imported the optional RSR suite outside its package.
With package-qualified test imports, NumPy 2.3.5 and the ngspice shared library
(libngspice.so.0), the same full discovery command passed 291 tests and 79
subtests with zero skips. The standalone command
`python -m unittest -q research.rsr.test_research` also passed all 12 tests.
