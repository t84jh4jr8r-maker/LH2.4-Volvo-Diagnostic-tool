# ECT R12 research registration
Owner-approved research-only registration, 2026-12-02. Target: 1994 Volvo 940 GL B230FB/AW, Bosch LH 0280000935 and EZK 0227400175 / Volvo 3531648. AGENTS.md remains binding. No vehicle hookup, live diagnosis, ECU writes, actuation or production merge approved.

## Documented observations
- Bosch 0280130032 / Volvo 1346030 dual NTC family: independent elements with common body return. Individual resistance test is pin-to-body, disconnected and de-energized. Installed part unverified.
- 1994 B230FB wiring printed pp22/34 and Mitchell pp14–15: sender terminal 1 to LH13 GR-W; terminal 2 to EZK2 R-SB. Physical harness and ground unverified. Separate cluster sender cannot establish ECU reading accuracy.
- Gauge 1362645-2 / FAE32400 candidate. 1362644-5 / FAE32390 reported V6 application; 3515285 catalog lead. Conflicting historical resistance references; no automatic year-based selection.
- Historical A2 DTC123 / A6 DTC224 temperature signal faults. Exact target timing and fallback unknown. TP32134/1 EE7 notes unstable connected LH voltage from MY92. Bosch 026 Curve A nominal comparator does not establish 032 tolerance.
- Earlier divider hypotheses are not approved parameters. No instantaneous fixed-divider conversion or raw LH/EZK voltage equality test. Historical VST averaging, ground sensitivity and adapter filtering do not prove live serial data or exact target conversion.
- Static ADC observations are not physical ECT mapping or validated temperature units. EZK175 ROM absent from pinned upstream. Field cases of intermittent NTC opens and terminal displacement are hypotheses, not thresholds.

## Boundary
Documentation and derived metadata only. No third-party ROM, manual, proprietary extracted curve, R6 executable/fixtures, active profile or runtime changes. Target transfer functions, real-time diagnosis and electrical safety remain UNVERIFIED. See evidence, integration, unresolved ledger and validation report.
