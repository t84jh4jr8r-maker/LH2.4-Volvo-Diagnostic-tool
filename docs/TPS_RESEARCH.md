# TPS research — B230FB / Bosch 935 (2026-12-02)

Read AGENTS.md first. This package is offline evidence and prototype code; no ECU writes, tuning, ROM redistribution or vehicle hookup. No production integration is implied.

## Findings and applicability
- Bosch 0280120325 / Volvo 3517068 candidate common mechanical dual-contact switch, not a potentiometer. Volvo 700/900 Data Sheet 1991–1994 Group 23, PDF p.15: https://volvoclub.org.uk/tech/data/700-900DataSheet91_94-Sec2a.pdf#page=15 . Verify exact application/terminal markings before connection; F/FB/FK/FT share hardware premise, not software profiles.
- Volvo 1994 940 wiring printed pp.22,34 (existing project evidence: data/sensor_reference.json; https://ozvolvo.org/archive/?book=908864f399). LH2 and EZK7 are candidate branches of the idle net. Compare as a shared node, not independent sensors. Physical LH3 WOT path remains unverified for exact car. Bosch labels 2/18/3 are not assumed identical to harness cavities.
- Historical Volvo TP32053/1 EA/EB printed pp.17–19 (https://ozvolvo.org/archive/?book=d229ebbd15): VST comparison around 1.2 V; closed near ground, open near battery. This is a tester reference, not comparator specification. TP32134/1 control-module tables https://www.240.se/litteratur/tp32134.pdf provide historical comparison; target verification pending.
- TP31361/1 E9 printed pp.41–42 https://manualzz.com/doc/6286537/volvo-lh-jetronic-2.4-fuel-system-service-manual : 2–3 kΩ with LH disconnected and idle contact open is a harness-side test, NOT the 935 pull-up or powered Thevenin resistance.
- Published community citations of MY1991 B230FB changes suggest DTC 2-1-3 and DTM2 3-3-3 removed. Original TP31699/1 or TP31698/1 page not recovered; treat as UNVERIFIED supporting lead, not factory proof.
- Read-only static analysis of two exact 935 public repository images: see tps_firmware_evidence.json. Both WOT-related flag and candidate adder are zero; the candidate conditional branch reads the flag and zero bypasses a bit test. This does NOT prove all uses of WOT are absent, nor prove DTC dispatch disabled. DTC code triple remains in the table. No user-car ROM identity check. Conservative diagnostic policy: do not flag absent WOT/213/333 responses; optional raw observation only. No WOT percentage.
- Historic adjustment criteria (0.15/0.45 mm and 1.6 ±0.4 Nm) are research leads, not target-approved tolerances. Do not mistake gauge gap for internal contact travel.

## Codex integration
1. Read tps_spec.json and tps_firmware_evidence.json; retain existing source audit/evidence status. Keep exact target profile separate; FT/FK remain empty.
2. Run python -m unittest discover -s tests -p test_tps_research.py. Use tps_diagnostics.observe on recorded voltage samples only. comparable requires synchronized samples, powered state and verified reference grounds. Threshold equality/uncertainty is indeterminate. Missing readings are not faults.
3. Add persistence, measured transition quality and correlated RPM/IAC/MAF context only after evidence for timing, load and conditions exists. A mismatch identifies a candidate net/reference issue, not necessarily a TPS failure.
4. For reproducible ROM audit use python -m research.tps.audit_rom /local/935_v1010205.bin /local/935_v1010307.bin. Source image identity checked with Git blob SHA-1; no raw tables emitted, no image modifications. Synthetic tests do not imply bench or vehicle verification.
5. Follow TPS_HARDWARE_REQUIREMENTS.md; default no hookup, no new production signal path. Record actual bench and vehicle results separately. Do not make virtual VST and DBOB one subsystem until validated.
