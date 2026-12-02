# ECT associated systems — wiring vs control semantics
Documented paths: 7/16:1 → LH13, 7/16:2 → EZK2. Separate NTC inputs, common body return. LH5/EZK20 historical reference candidates, not ground design approval. Cluster independent; exact cluster pinout unverified.

| System | Path | Scope |
|---|---|---|
| Injector | LH18 output | ECT cold-start/warmup association, no target map claim |
| IAC | LH33 output | Temperature-related idle candidate; no XDF physical units |
| Lambda | LH24 input | Temperature-related feedback entry candidate; no exact enable threshold |
| Load/RPM | LH25 → EZK8, EZK17 → LH1 | Engine context, not ECT data link |
| Ignition | EZK16 → power stage | Temperature correction candidate, no 175 map proof |
| Knock | EZK knock input | Historical temperature enable context only |
| Fan | LH10/11 in supported configurations | 935/AW equipment and thresholds unverified |
| DTC | LH12 → A2, EZK1 → A6 | Read-only reference, no unverified protocol |

Codex: documentation only. Do not activate channels, transmit commands, write ECU, merge or change runtime. No LH/EZK raw voltage equality test. Calibrated comparison needs qualified timebase, sample windows, error budget, thermal context, clipping/dropout checks. AGENTS.md safety gates remain mandatory.
