# 복합 진단 연구 / CPS × knock × ignition × enrichment
2026-12-02. Independent cross-signal research section, not a component spec or vehicle-ready algorithm. [Individual knock research](../KNOCK_SENSOR_RESEARCH.md) · [Existing CPS audit](../../cps_voltage_audit.py) · [Stall trace](../../stall_trace.py) · [Electrical review](../BREAKOUT_ELECTRICAL_REVIEW.md).

## Observation graph
| Signal | Candidate route | Purpose |
|---|---|---|
| CPS D0 | EZK10/23 differential; 11 shield | angle/rotation reference candidate; DNP |
| D1 RPM | EZK17→LH1 | RPM, not absolute phase |
| Knock | EZK13–12 differential | vibration; DNP |
| Ignition | EZK16→power stage | timing event candidate, not necessarily actual spark |
| Load | LH25→EZK8 | operating context |
| ECT | LH13/EZK2 | warm-up and enable context |
| Enrichment | EZK4→LH28 | request/status candidate, FB route unresolved |
| DTC | A6 143 / A2 312 | historical stored state, not live evidence |

S1 historical family reference only: ~7.5 kHz, −15°/+55° TDC window, comparison to reference vibration and prior three-ignition-pulse correction lead. No independent target confirmation. See S1 locator in individual section. An elevated vibration level is not sufficient to confirm knock.

## Calculated timing (not measured)
For constant RPM, duration_ms = 1000 × 70/(6 × rpm); nominal cycles = duration_ms × 7.5. 775 rpm 15.05 ms, 1500 7.78, 2000 5.83, 3000 3.89, 4000 2.92, 5000 2.33, 6000 1.94. At varying speed use validated timestamped crank-angle interpolation. No fixed sample-count window. No actual cylinder attribution without a verified 720° phase reference: crank reference repeats every 360°. D1 alone cannot authorize absolute angular windows. No hard-coded tooth geometry, polarity or TDC offset until confirmed for target.

## Offline capture contract and gating
Use common monotonic clock, session ID, sample sequence, channel IDs, raw calibrated voltages, reference points, clipping/drop counters, ADC/edge timing uncertainty, anti-aliasing response and channel skew. Validate crank geometry, missing-tooth reference, phase and TDC offset; invalidate affected windows on overflow, gaps, clipping, reset, missing samples, uncertain calibration or lost synchronization. Existing D0 queue overflow behavior documented in electrical review must be handled; no changes to existing modules in this commit.

## Implementation handoff (not yet implemented)
1. Offline only, read synthetic or recorded captures; no active commands. Gate relative window eligibility on verified geometry/TDC reference, common clock, valid calibration and integrity; gate cylinder identification separately on verified phase.
2. Compute band-limited energy, peak and reference ratio with explicitly experimental filter/width; 7.5 kHz is family center, not verified bandwidth. 100 kS/s is an initial design hypothesis; characterize anti-aliasing, timing skew and headroom.
3. Correlate vibration with ignition events, load, ECT and optional enrichment. Separate stored code from observed signal. Do not infer actual timing retard without validated absolute timing and base timing. Request signal is not knock count.
4. Report candidates (vibration elevated, timing changed, path mismatch, invalid capture); never label confirmed knock, cylinder, failed component or exact retard without appropriate independent evidence. Default WOT or enrichment-specific diagnosis not enabled from generic profile.
5. Test: steady/variable RPM; angle/window boundaries; missing teeth; reset/overflow; ambiguous phase; clipping; dropped/asynchronous channels; vibration outside vs inside candidate window; missing enrichment; historical DTC143; no physical units from XDF. Use synthetic signals only for bench setup. Keep Virtual VST and DBOB separate until verified.
6. Integrate with existing cps_voltage_audit.py/stall_trace.py/D0 only after compatibility and regression tests. Separate source-side waveform from conditioned RPM; do not overwrite CPS code or extend live connection.

## Approval gates
Source review, isolated surrogate bench loading/transfer function, channel limits and unpowered/fault verification, FMEA, timing/phase validation, bench approval, then separately approved passive vehicle capture. No real vehicle connection, ECU writes, tuning, actuator commands or induced knock. No implementation or host tests claimed for this research-only commit.
