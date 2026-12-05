# LH2.4 comparative firmware R6 closure and R7 handoff

Date: 2026-12-05. Scope: RESEARCH_ONLY, Bosch 937 and 962 comparison firmware. This is an administrative stage closure, not a verification pass.

## Disposition

- R6: CLOSED_WITH_OPEN_ISSUES. Symbolic analysis prototype implemented; completeness and global correctness not established.
- R6 verification passed: false. R7: next, not started by this change.
- Global operand resolution: 0 of 352; all 352 remain OPEN / UNVERIFIED.
- 937: 173; 962: 179. The accompanying [operand handoff ledger](r6_r7_operand_handoff.json) preserves each original ID, not merely totals.
- No transfer of evidence to target Bosch 0280000935; no target vehicle connection approval, ECU writes, tuning, ROM changes or unverified transmission. Existing AGENTS.md and safety gates remain binding.

## Frozen evidence and limitations

Private source: LH24_R6_STAGE19_RESIDUAL_REAUDIT.zip, SHA-256 291dbcbfd9bd10376af1cf0638b67c74ec47c1ac7642798ae9975b1e1730051f. The archive includes earlier local domains, 29 residual alias rows, 21 reaudited sites, counterexamples and candidate instruction lists. Raw third-party ROMs, XDFs and extracted proprietary tables are deliberately excluded from this public contribution.

Local archive verification for this handoff: manifest hashes checked and `python r6_stage19/check_results.py .` passed (352 unique IDs, 21 site coverage, prior ledger preservation, both counterexamples, zero global promotions). This does not independently validate CPU semantics. To reproduce with authorized private archive: extract, run `sha256sum -c r6_stage19/MANIFEST.sha256`, then `python r6_stage19/audit.py .` and `python r6_stage19/check_results.py .` from extracted root.

R6-19 evidence reports 14,929 candidate instruction byte matches (7,398/7,531), not completeness; symbolic transfer, graph joins, function summaries, local domain evaluation and limited loop models are implemented prototypes. CFG assumptions, indirect entry, hardware behavior and asynchronous execution remain unresolved. Earlier R6 stages must remain historical evidence, not promoted automatically.

The 21 residual sites classify as: 3 conditional no-D5, 2 conditional nonexecution, 12 conditional count bound, 2 conditional bank bound, 2 open RAM5E witness sites. These are not global exclusions. Two distinct local counterexample mechanisms remain: RAM5E=0x9C can produce D5; bank 3 copy alias can change the pointer itself. Actual reachability of either is unproven. The normal 5E cycle 0..19 and RAM75<=3 are conditional hypotheses, not global invariants.

## Open obligations and routing

| ID | Obligation | Next method | Status |
|---|---|---|---|
| R6-O01 | RAM 5E writer invariant including indirect aliases and initialization; retain 0x9C witness | R7 bit-vector SMT | OPEN |
| R6-O02 | RAM 75 bound 0..3 including all writers and alternate entries | R7 bit-vector SMT | OPEN |
| R6-O03 | Copy-call PSW register bank constraints; retain bank 3 alias witness | R7 SMT, R8 execution | OPEN |
| R6-O04 | Stack and IRQ noninterference, nesting, SP wraparound and hardware-specific behavior | R8/R9 | OPEN |
| R6-O05 | Indirect-dispatch entry and mode transitions; avoid circular CFG assumptions; retain all candidate targets | R7/R8/R10 | OPEN |
| R6-O06 | Complex loop invariants and memory alias precision | R7/R8 | OPEN |
| R6-O07 | Independent instruction/flag/decoder semantics and instruction coverage | R8/R10 | OPEN |
| R6-O08 | 352 operand obligations; update individually with proof, counterexample or blocker | R7–R12 | OPEN |
| R6-O09 | Target 935 firmware and physical MCU/XDATA applicability | independent source/hardware evidence; R9 | BLOCKED |

## R7 acceptance protocol

1. Load exact private input identified by hash and reconcile the 352 IDs, not aggregate counts alone. Use fixed-width bit vectors and explicit memory spaces, bank selection, wraparound and side effects.
2. Start with O01/O02/O03 local proof obligations. Record assumptions, source locations, solver/version, query, SAT/UNSAT/UNKNOWN, counterexample and replay outcome. A local SAT witness does not establish global reachability; local UNSAT does not establish a global invariant.
3. Do not use a restricted indirect-target graph to prove its own restriction. Keep unsupported hardware, unknown interrupt effects and missing entry evidence as explicit blockers.
4. Preserve conditional findings and every unresolved ID. Stage closure is independent of verification pass. At the end of R7, hand off any obligations not answerable by SMT to R8/R9/R10 rather than repeating local analysis indefinitely.
5. R8 execution verification; R9 IRQ/XDATA hardware; R10 independent disassembly; R11 regenerate the derived corpus; R12 independent audit. These are research stages, not changes to the repository's top-level 14-stage roadmap.

No changes to operational diagnostic code, evidence database, wiring approvals, channel safety, verified catalogue, default branch or vehicle authorization are requested by this document.
