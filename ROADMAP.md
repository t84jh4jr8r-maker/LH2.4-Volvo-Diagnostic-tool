# 14-stage master roadmap
Completion requires evidence and tests, not a percentage estimate. Partial work is not complete.
1. Environment: Git/Python/Java/Ghidra Headless/SQLite/pytest, MCU support, repository permissions, checkpoints and logs.
2. Source freeze: clone primary repo, pin commit, SHA256 manifest, duplicate/corruption/license audit, local manuals and original firmware inventory.
3. Extract all files: classify every tree entry, PDF pages/figures, TXT, XDF, ODS, ZIP, PCB, missing sources.
4. Hardware: exact MCU, clock, RAM/SFR, ADC, timers, IRQ, UART, hybrid, input protection, drivers, watchdog, power/ground, physical layer, 1994 wiring.
5. Disassembly: all 256 opcode slots incl reserved, lengths, operands, branches, vectors, recursive CFG, indirect jumps, code/data separation, Ghidra cross-check, tests.
6. LH935: full ROM diff, checksum, startup, main, IRQ, functions, blocks, IRAM/XRAM/SFR, tables, indirect references, states, unresolved map.
7. XDF: all 935 and 175-related definitions, versions, bounds, size/type/endian, equations, units, axes, duplicates, conflicts, code xrefs.
8. LH model: AMM, ECT, voltage, O2, lambda, adaptation, injection, cold/warm/accel/decel, idle/IAC, PN/AC, VSS, relays, burnoff, limp, DTC.
9. EZK175: exact ROM/PCB, MCU, crank/RPM, load, ignition, ECT, knock/retard/recovery, dwell, idle, powerstage, enrichment, DTC, diagnostics.
10. VST: official docs, applicability, physical layer, UART/baud/parity, init, handshake, echo/complement, timeouts, blocks/checksum, states, read-only allowlist, offline emulator tests. No active writes.
11. Breakout: channel requirements, AFE, ADC, MCU, RPM/VR, power, grounding/shield, isolation, wireless, fault/unpowered, FMEA, simulation, schematic, PCB, bench.
12. Integration: recover original firmware, reproduce tests, ADC/edge timing/loss/bandwidth, VST and ROM/manual models, idle/start/stall/fuel/ignition, LH/EZK comparisons, trip, confidence.
13. UI: VST/breakout, gauges, waveforms, pinmap, DTC, references, replay, reports/export, profiles, evidence status.
14. Verification: unit/integration/regression/fuzz, loss, endurance, recovery, faults, false positives, ECU bench, safety approval, stationary and driving validation, final B230FB signoff.

First Codex task: inspect current repo and prototype; run tests; create environment report and private source manifest; implement resumable audit of primary repo. No public commit of raw third-party data. Stop only blocked tasks, continue independent work. Keep evidence and progress machine-readable. Ghidra/Internet availability in cloud is unverified.
