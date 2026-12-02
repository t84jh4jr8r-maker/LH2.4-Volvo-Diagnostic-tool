# 노크 센서 개별 연구 / Knock sensor research R2
2026-12-02. Target: owner-confirmed 1994 940 GL B230FB/AW, LH 0280000935, EZK 0227400175 / Volvo 3531648. Follow AGENTS.md. This is approved research registration, not production or vehicle release. Earlier R1/R2 conversational findings are consolidated; prior citations were not all independently reopened in this upload. Machine-readable source ledger: research/knock/knock_spec.json.

## Sensor identity and physical evidence
- Prior Volvo data-book finding S2: Bosch 0261231046 / Volvo 1367644-0; passive piezoelectric, two terminals; service torque candidate 20 N·m. Part and torque by engine/market/year require original-page and actual fitment verification. Do not treat historical 15–25 N·m family tolerance as an alternative service specification.
- S5: same-number single-sample piezo capacitance observation 1000 pF. Not a nominal tolerance or guaranteed installed impedance. M8 and KS-1-S are prior leads. 70 Hz–36 kHz describes experiment amplifier, not sensor response.
- Cross-number leads not revalidated: Porsche 94460614500, Kia 0K01C18921, Renault 7431367644/7700871678, Saab 9142415, GM 93261954, ZMZ 40638550000. Saab 0261231006 is not the same Bosch number. Aftermarket 18.3855AT 900–1300 pF is a comparison lead only; no supplier spec imported as Bosch spec. Exact sensitivity, capacitance tolerance, insulation, peak output, temperature and response UNVERIFIED.

## Engine screening (not runtime profiles)
| Engine | EZK suffix candidates from prior research | Knock enrichment |
|---|---|---|
| B230F | 140/146/169 (year/market dependent) | 940 family source S7 reportedly excludes B230F; older 240 references differ. Do not universalize. |
| B230FB | 175 owner-confirmed; B230G same-unit lead | candidate only; exact 1994 LH28/EZK4 wiring and enablement pending |
| B230FK | 148/207/219 catalog leads; exact fitment unresolved | candidate, profile empty |
| B230FT | 148/149/214/219/207 historical leads, EGR/transmission/market dependent | family function documented, per-variant mapping pending |
Hardware sharing is a research premise, not proof of equal calibration. B230FK cannot be proven from 1991–94 data alone. No activation of F/FT/FK profiles.

## Factory signal and diagnostics
- S4 and existing project data/sensor_reference.json: 7/24 → EZK13 signal, EZK12 return. S3 p.178 return relationship to EZK20 is historical; do not connect grounds based on that.
- S3 pp.94–95 historical 143 low/missing KS signal, warm engine and >2000 rpm reference. Near-zero continuity/open insulation are harness checks, not sensor resistance specs. Exact 175 enablement, amplitude, timing and DTC dispatch unknown.
- S3 pp.19,44 historical leads: <60°C control inhibition, ~10° fallback retard, exception to automatic recovery. Exact 175 behavior and recovery unknown. Stored DTC not proof of active fallback.
- S1 historical family OCR leads: nominal 7.5 kHz, −15° to +55° TDC window, adaptive comparison, per-cylinder correction, three ignition pulses delay. Prior 14° max and 0.375° step references not target approved. Original scan and exact system applicability must be checked; OCR alignment uncertain. No verified filter bandwidth, voltage threshold or exact 175 detection window.
- S7 candidate EZK4 → LH28 enrichment/status: B230F and B204FT/GT reportedly excluded. Reported key-on 900–950 mV and idle ~7.5 V; other historical diagnostic leads key-on 600–900 mV and cranking ~6 V. Keep separate; exact page and conditions pending. Do not infer logic waveform from meter averages, combine limits or equate request to real knock. DTC312 is a possible inter-module signal path fault, not KS diagnosis. Ground-going request and all-cylinder condition are leads, not target-verified.
- No deliberate knock induction or active ECU commands.

## Firmware findings
See research/knock/firmware_evidence.json. Prior read-only comparison of eight 32 KiB images (262144 bytes); exact 175 ROM absent from pinned tree, but 175 XDF and PCB photo present. A and B XDF candidate addresses differ; both contain second-window recovery title/embedded-address inconsistency. 140/146 have two all-FF candidate windows per field. 148 layout not established by membership. Repeated 8 KiB blocks do not prove runtime bank selection. No raw data/maps or ROM redistribution. No units, thresholds or code reachability inferred from XDF alone. Need 175 ROM provenance, full code references and PCB analog trace.

## Hardware and outstanding evidence
Proposed calculation-only goals: differential input resistance ≥10 MΩ, added differential capacitance ≤10 pF inclusive of connector/cable/protection, 100 kS/s candidate. At 1 nF and 7.5 kHz ideal |Xc|≈21.2 kΩ. Simple isolated capacitive model loss Cadd/(Cs+Cadd): 10/20/50/100/500 pF → 0.99/1.96/4.76/9.09/33.33%. Excludes installed EZK, common-mode, leakage and cables; not safety proof. Exact voltage/transients, source impedance, leakage, filter bandwidth, accuracy, capacitance and fault/unpowered behavior remain UNVERIFIED. Raw channel DNP. No hookup. Bench safety gate per AGENTS.md; see separate integration section.
Priority: obtain 175 ROM and PCB input IC/trace; maximum sensor transient and analog loading; actual filter/time window and 143 recovery; exact FB enrichment route. No completed production code claimed.

## Source ledger
- S1 Volvo TP31397/1 Group 28 Ignition Systems: https://samraeng.com/IGNITION/Volvo%20TP%2031397-1%20Ignition-OCR.pdf — printed pp.30–33, prior OCR reading; original page alignment not revalidated; historical EZ-K family.
- S2 Volvo 700/900 Data Sheet 1991–94 Group 28: https://www.volvoclub.org.uk/tech/data/700-900DataSheet91_94-Sec2a.pdf#page=24 — PDF p.24, prior research; model-year family, not as-built car.
- S3 Volvo TP32134/1: https://www.240.se/litteratur/tp32134.pdf — printed pp.19,44,94–95,178; prior research; historical 240 B230F.
- S4 1994 Volvo 940 wiring: https://ozvolvo.org/archive/?book=908864f399 — printed pp.22,34; existing project wiring evidence; B230FB diagram, not as-built verification.
- S5 Elektor March/April 2015: https://sti.passtek.net/revues/Elektor_EN/2015/EN201503.pdf#page=98 — printed pp.98–99; prior same-part experiment; one 0261231046 sample.
- S6 Pinned upstream reverse-engineering archive: https://github.com/redblockpowered/lh-jetronic/tree/18cd59919784a22df038236d8d6df50f1b328944 — ez116k/ and hardware/; public community artifact, not Bosch validation.
- S7 Volvo 940 1991 workshop signal description: https://workshop-manuals.com/volvo/940_1991_factory/2_engine_with_mountings_and_equipment/28_ignition_and_control_systems/specifications_electrical_electronic/signal_description_control_module/ — signal description, prior research; exact subpage and wording pending; 940 family.
- S8 Existing project electrical and wiring review: https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/blob/fb2e5863bade9f346e35fea832c9a964504a74a7/docs/BREAKOUT_ELECTRICAL_REVIEW.md — D0/D1 and safety gates; project baseline.
