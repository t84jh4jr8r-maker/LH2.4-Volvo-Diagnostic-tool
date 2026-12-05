# R6 symbolic analysis — reviewed stage evidence (1–19)

All results refer to the supplied 937/962 images only. All 352 baseline operand IDs remain globally OPEN. R6 closure is administrative. Sources and actual script entry points are indexed in PRIVATE_RESEARCH_ARCHIVES.tsv. Do not use a preceding experiment as production code or a later model as a proof of its own assumptions.

| Stage | Retained result | Explicit limit / supersession |
|---|---|---|
| 1 | Local symbolic transfer and backward chain for 352 targets; 138 improved expressions, 251 chains | local only; partial instruction set |
| 2 | 153,344 reverse nodes, 332 rows with return candidate, 348 with guard; 284 budget rows | 512-node, depth-3 limit; structural not solved |
| 3 | 1,186 substitutions, 66 changed rows, 7 local constants | starts at local chain entry, 256-step / 24,000-character limits; alias/stack barriers |
| 4 | Functional IRAM select/store, PSW bank, call stack; 3,117 unique per-ECU transfer entries, 52,855 edge occurrences | not composed; partial SFR/IRQ/flags |
| 5 | 167,081 context nodes, 183,433 relations, 17,350 joins, 2,040 loop SCCs; 51,053 opaque relations | SCCs not recurrence proofs; partial effects not identity |
| 6 | Transfer expression patches for all 51,053 opaque edge occurrences | syntax coverage only; replaced by re-derived opcode transfers in stage 7 |
| 7 | 352 fixed-point rows; 187,202 propagation steps, 180,711 reached edge occurrences, 52 rows with known address bits, 20 improved from propagation, 34 missing root state | fixed bounded graph; no independent CPU conformance; corrected DPH/DPL interpretation |
| 8 | whole-corpus graph and call-site summary fixed points, 1,390,089 dependency nodes / 1,845,520 relations, 8 loop summaries; 348/352 have state in at least one converged model, 4 conditional exclusions; 114 known-bit rows | unrestricted full-stack 937 run and refined context experiment did not converge; 962 refined experiment not run; candidate writers are not unique proven sources |
| 9 | 256 input values per BIN; 471/467 RAM writer candidates in saved context, exact address matches 26/27 | restricted dispatch graph cannot prove its own restriction |
| 10 | unknown-entry writer inventory: D1B 504/488 candidates, 28 exact address sites each, 9 constant sites each; 1F 470/455, 17 exact sites each, 5 constant sites each; SBUF -> 1F -> 1B local relation | decoded corpus and transfer model only; distinct context from dispatcher (stage 13) |
| 11 | 139 previously absent arithmetic target starts reviewed; 84 inside existing instruction, 55 other decode candidates, 132 new candidate starts | no new executable confirmation, independent decode still open |
| 12 | common 80-byte window, 37 two-byte records + six one-byte handlers; six tail destinations are existing starts | structural only; full 256-input domain retained |
| 13 | 43 index transitions per ECU, 22,016 local instruction trials; distinct IRAM/XDATA backup contexts | synthetic bank-0, stable input, no IRQ; conditional domain not invariant |
| 14 | upper IRAM reset, 290 indirect write sites, 464 call stack and 38 PUSH sites; 36 copy calls, 6 conditional D5 hits; 2,560 local checks | alternate writer invalidates unconditional 43-index closure; not global reachability witness |
| 15 | two copy-call setup gaps conditionally resolved; 34,818 local checks, mode-prefix 16,384 per ECU; 1,860 new-mode cases per ECU retain index/delay | mode guards do not prove initial domain; stack calculations conditional |
| 16 | 38,987 structural stack states (5 roots per ECU); 10/290 conditional alias exclusions; expanded sensitivity 937 cap 350,000 and observed 27 bytes, 962 30,051 and 9 bytes | no whole-firmware maximum; retained indirect/return/IRQ frontiers |
| 17 | independent local byte-domain analyzer, 13,040 transfers, 203/290 conditional alias exclusions, 59 restricted operands incl. 13 singleton, 49 narrower cardinalities | straight-chain under listed entry/IRQ assumptions; logical not physical addresses |
| 18 | 113,520 transfers, 58 more CFG-conditional exclusions, 29 residual rows; 37 IRAM operand restrictions incl. 20 singleton; 7 loop sequences, 28 bank trials | max 120 nodes per target; different domains not intersected; 21 sites lack specific reason at this stage |
| 19 | all 21 residual sites given local evidence (3 no-D5, 2 nonexecution, 12 count-dependent, 2 bank-dependent, 2 witness sites); two local counterexample mechanisms; 352 and 29 prior rows preserved | no global exclusions; arithmetic trials not independent CPU emulation |

## Reusable R6 analysis relationships

### Symbolic/address modeling
Logical memory spaces must remain distinct: IRAM indirect upper RAM vs direct SFR, CODE ROM, logical XDATA. Active bank register address = (PSW & 0x18) + register index under the standard MCS-51 model. Use functional store/select, weak update for may-alias writes, join to unknown on incompatible values, never silently treat unsupported effects as identity. For MOVX @Ri, P2 latch concatenation is only a logical addressing hypothesis, not a physical address decode. Stage 7 tests included 262,144 exhaustive 8-bit ADD/SUB carry cases and 8,192 sampled flag checks; 255 non-reserved opcode shapes exercised, not independent semantics certification. R6-7 source engine and stage 17/18 alternative domain methods are archived; do not mix incompatible domains.

Conditional address examples: XDATA F700 at 937 3616 / 962 3750; IRAM 8E at 0F6C/0FD5, 94 at 1B38/1BB9 and 1B39/1BBA, C2 at 238F/2442. Later local CFG candidates: A8 at 061A/0631, 99 at 0716/0739, B1 at 08D4/08F7, B6 at 08F1/0914, 71 at 1090/10F9, A4 at 128E/12FA, DB at 2E32/2EF1, DA at 2E67/2F27. Each retains the original scope and private chain; no automatic diagnostic meaning.

### Dispatch and saved contexts
Indirect jump at 937 322A / 962 332D: let base = 3227/332A, index = (IRAM[1B]+0x72) mod 256; destination = base + CODE[base+index] (logical 16-bit calculation). All 256 input cases yield 110/107 unique arithmetic destinations; 72/67 not in the frozen corpus, 84 total inside prior instruction boundaries. Keep them as unresolved candidates, not invalidated code. The common 80-byte window is 3299..32E8 / 339C..33EB. Local record handlers read CODE 21 times and IRAM 16 times; tail handlers read SFR four times and perform bit actions twice. 43 modeled indices: 0,2,...,72,74,75,76,77,78,79. Two-byte records advance +2; tail +1 except last returns to 12. Delay decrements first, dispatch when zero; delay set to 4 for indices 77 and 78, else 1. Conditional recurrent period 43 gate calls, not real time.

IRAM D2..D8 <-> work IRAM 18..1E (index D5); distinct logical XDATA F706..F70D <-> 18..1F (index F709). Stage 10 SBUF copy at 34C8/35DA sets 1F; next copy/inc sets 1B=(SBUF+1) mod 256 locally; it does not by itself source the other dispatch context. Physical memory aliases and hardware behavior unknown.

Reset at 00D1..00D8 clears IRAM 80..DC (93 bytes), D3/D5 initially zero. If preserved, first dispatch occurs at gate call 256, not call 1. Competing save calls 937 2EC6/302F/3292 and 962 2F86/30F2/3395 can write D5 from 1B. Alternate mode uses D5=(old 1B+1) mod 256; 38/43 modeled indices leave previous domain under unguarded local substitution. This is a local counterexample to a blanket transition invariant, not a proven runtime path.

Mode bit 71 = IRAM 2E bit 1. Mode-prefix synthetic trials cover bits 71,70,F0,B0,B5, RAM18, and RAM43==FF vs !=FF. New-mode entry may preserve old index/delay; 1,860 cases/ECU. At one synthetic new-mode state all 256 indices reach the gate (213 outside prior domain). No claim that all inputs actually occur. Two formerly unresolved copy calls at 10B5/111E call helper 287C/2959, copy IRAM 18..1F to 69..70 or 10..17 based on bit55; D5 excluded only under stated bank/stack/entry assumptions.

### Stack and alias constraints
SP setup 006F = DC, within reviewed corpus. Sequential pushes depth 1..35 use DD..FF, depth 36 wraps, first D2 touch at 246 and D5 at 249. R5 local 0053 path uses max 7 explicit/call stack bytes; including assumed 2 hardware entry bytes gives 9 local additional bytes. R6-16 direct structural paths: foreground, 000B, 0053 observed 9; 0023,004B observed 2. 937 expanded hypothetical graph observed 27 and hit cap. None is a whole-firmware upper bound.

D5 audit counts: 290 original indirect RAM write sites (153/137); 203 straight-chain and 58 further CFG exclusions under different assumptions; 29 residual rows, four conditional write witnesses, two loop-bound exclusions, two copy-context exclusions, 21 reaudited at stage 19. Stage 19's 21 include 12 count-dependent (RAM75<=3) and two bank-dependent. No global exclusion of any site. Maintain explicit counterexamples: RAM5E=9C yields D5 in both; bank3 copy writes into register backing IRAM19, altering R1 and enabling D5 address after increment. Normal counter 5E 0..19 produces C3..CA only if writer/initialization invariant holds. RAM75<=3 is a hypothesis supported by local ROM limit, not a global invariant. Actual bank, IRQ, stack, and indirect-entry reachability unresolved.

## Correction policy (not active findings)
Withdraw the following overclaims: universal 43-index range; treating all 110/107 targets as actual code or all 84 overlaps as impossible; direct SBUF causation of the IRAM-backed dispatcher; 9-byte global stack cap; all 51,053 transfer patches as proven semantics; local alias exclusions as global; treating R6 convergence as execution completeness; 935/175 physical applicability. Preserve originals only in private historical archives, and use the corrected statements above. Source and model facts are distinguished; no claimed ECU write or vehicle testing.

The remaining obligations are R6-O01..O09 in the closure file. R7 may start; no claim SMT has run.
