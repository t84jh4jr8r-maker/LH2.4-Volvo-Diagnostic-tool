# Consolidated research baseline — 937/962, R1–R6 (2026-12-05)

Status: RESEARCH_ONLY; R6 CLOSED_WITH_OPEN_ISSUES, verification_passed=false. This document is the corrected public evidence index, not an ECU implementation, calibration catalogue, or 935 compatibility claim. The source archives remain private under AGENTS.md. Two numbering schemes were used historically: early ADX/XDF/XDL R1–R7 and later no-drop/flow R1–R6 (with R6 substages 1–19). They are separate from the repository's top-level roadmap.

Evidence convention: **SOURCE** = source-specific structural observation; **LOCAL** = conditional calculation or synthetic instruction/model trial; **MODEL** = candidate result in a limited analysis graph; **OPEN** = unproven. These do not replace project evidence statuses; local/model results are not BENCH_VERIFIED or VEHICLE_VERIFIED. All actual runtime/physical applicability remains UNVERIFIED. Source archive hashes and reproduction entry points: [private archive index](PRIVATE_RESEARCH_ARCHIVES.tsv). Retain original source unchanged.

## A. ADX / XDF / XDL foundation

Source: LH24_FINAL_COMMIT_EVIDENCE.zip (facts.json, sources.json, README.md); original 937 debug-enabled image and 962 file. Neither a physical RAM capture nor stock-provenance certificate.

| Evidence | Corrected observation | Scope |
|---|---|---|
| A01 | 937 ADX 56 request/response pairs; 55 unique addresses (one duplicated), 62 variable/formula definitions; no actual ECU RAM samples | SOURCE; protocol/units open |
| A02 | 937 XDF 585 storage definitions, 831 equations, 1,894 VAR declarations, 1,063 address declarations of which 1,062 in bounds; 4,183 logical slots; 2,227 unique directly referenced BIN bytes of 32,768 | SOURCE |
| A03 | 937 slots: 2,449 raw conversion candidates, 8 mask-only, 223 linked raw, 1,285 literals, 49 placeholders, 7 out of range, 161 linked with no raw, 1 missing link. Selector models differ in 248 cells (243 numeric/failure differences). | SOURCE/MODEL; no native parity |
| A04 | 962 XDF 670 storage definitions, 945 equations, 2,007 VAR declarations, 1,063 address declarations all in bounds; 4,375 logical slots. Shared object IDs 103, shared axis records 307. | SOURCE; shared IDs not semantic equivalence |
| A05 | 52/52 big-endian pointer words match XDF start locations per BIN (937 39CF, 962 622D); little-endian 0/52; offset +285E for matched pointers only. | SOURCE |
| A06 | 196 scoped address expressions, 195 exact suffix matches with one-based interpretation, none with zero-based. | SOURCE; author intent only |
| A07 | XDL 56 descriptor slots of 51 bytes, 38 full ADX ID/name matches; 1,839 13-byte records from 0B54, next-offset consistency. Echo matches 1,773/1,839; alternate index interpretation 1,839/1,839. | SOURCE; time unit, physical data and crash cause OPEN |
| A08 | 937 object 0x643 address 0x3BD65 outside image; 0x3D65 correction candidate supported by 962 corresponding address. 0x6074:y missing link both; 0x4483 Y binding unresolved; 0xFFFF virtual helper not a real image location. | SOURCE/OPEN; preserve original XDF |
| A09 | 937/962 similar serial read/response instruction pattern at 0666/067D; serial vector targets 2BBD/2C6C. | SOURCE; no baud, physical protocol or debug hookup approval |
| A10 | Observed complement relationships in checksum bytes; no CRC identification. | SOURCE/OPEN |

ADX definitions, formula variables, axis values, actual engine-control meaning and native TunerPro behavior are not interchangeable. The original ADX/XDF/XDL and detailed proprietary tables are not published. For further exact definitions use the private archive index and original hashes.

## B. Comparative ROM cross-reference

Sources: LH24_DEEP_XREF_937_962_935.zip README, LH24_COMMON_VALUE_AUDIT.zip, later R3/R4 overlays. Prefer the later corrections.

- B01 (SOURCE): true pointer-bounded mapped window is 1,188 bytes, 1,088 equal and 100 different; earlier 1,213-byte comparison included 25 bytes after the final 7-byte table. Do not classify the trailer as calibration.
- B02 (SOURCE/LOCAL): common lookup helpers at 937 262C and 962 26F2 load a header byte into R0 and then indirect IRAM. Header candidates 31, 4F, 55 correspond to source RPM/load/temperature labels, not independently validated units.
- B03 (LOCAL): 937 0490/0498/049B and 962 04A7/04AF/04B2 cross-call structure reads B9:BA, adds a big-endian 16-bit value to R4:R5 with carry, stores BC:BD. Subsequent processing exists; final physical injection duration not established.
- B04 (MODEL): ADX address inventory has candidate access evidence for 54/55 in 937 and 51/55 in 962 at the deep-xref stage; the 937 ADX is only an address inventory for 962. No absence proof for other addresses.
- B05 (LOCAL): three 962 map bodies have +1/-1 relationships to the central map across 25 cells each. Later R4 confirms MAP17–19 read results undergo 0x80 subtraction before A0 storage, then sign/absolute-value logic to A1; physical control purpose unverified. No generic application to all maps or 937.
- B06 (SOURCE lead): Volvo Group 23 p.28 identifies B230FB 1992–95, Volvo 3547777, Bosch 935. Source URL: https://www.volvoclub.org.uk/faq/Images-Parts/Volvo-ECUList.pdf . 935 BIN unavailable. Community EPROM lead is not source authentication. 937 debug board modification is outside project scope.

## C. No-drop flow R1–R5

| Stage | Reusable results | Limit |
|---|---|---|
| R1 | 2,188 operand records (1,069/1,119), candidate-bearing 544/578, frontiers 539/557; 23/52 map candidates each; per-operand trace IDs; every BIN byte/definition/VAR/MATH inventoried | Backward barriers at calls and DPTR increment; candidate and frontier may coexist |
| R2 | 518/1,066 previously candidate-less records get forward candidates, 548 remain. MOVC 501/662 finite, 563 finite or bounded index; 48/104 map links. 4-bank/context worklist and memory model. | One call-site context; no full IRQ/branch feasibility; 99 ROM without finite/bounded address |
| R3 | 21,788 unclassified bytes -> 135 after evidence candidates; 14,929 converged decoded instruction candidates (7,398/7,531), expanded operand ledger 2,724 with 580 candidate-less, MOVC 840 with 92 without candidates. 104 map slots retained; 129 code/XDF overlap bytes classified for review. | Byte classification and candidate coverage not semantic completeness; hypothesis graph, manual continuation and RETI caveats |
| R4 | 134/135 unclassified bytes gain local decode candidates; 72/92 new ROM candidates, 20 numeric addresses still unresolved. 96/580 new operand candidates; 484 remain. 2,490,368 local arithmetic cases and 7,776 local map trials. | Synthetic inputs; no full ECU execution, physical meaning or independent decoder proof |
| R5 | 132/484 further candidates/limits, 352 remain (173/179). Remaining ROM 20: 12 conditionally excluded for even selector domain, 4 conditional branch exclusion, 4 input-dependent expressions. 208 pointer, 4,928 temperature, 896 chained-call trials. IRQ 0053 local 1,792 stack states and three top-level return sites per ECU. | No global reachability, nested IRQ, physical memory or native XDF parity proof |

Combined XDF R2/R3 ledger: 8,558 logical slots, 5,524 raw-bearing, 2,550 literal, 124 placeholder, 360 unresolved (350 virtual temperature-axis candidates, 8 flag-display candidates, 2 missing axis links). 6 equation evaluation blocks retained (937 out-of-bounds and 962 five original divide-by-zero equations; 25X continuous extension is only a candidate). Original equation undefined at zero. 129 code/XDF overlap review bytes include 128 Code Trace display bytes and one address/title inconsistency; no silent repair.

### R3–R5 local reference points

- Temperature helper 937 2929 / 962 2A07, input work RAM 55, local indexed interpolation (index 0–6 with fraction steps); physical temperature/units unconfirmed.
- R3/R4 triple-map selection local comparisons (RAM CA, thresholds, carry) and R4 normalization are model facts, not inferred physical calibration.
- Candidate unused-byte status: 937 1EF8 and 1EFF are operands of JZ/SJMP in the existing decode; 962 29BF is zero after RET. No global dead-code proof. Corrected ECU attribution supersedes any earlier conflicting summary.
- 935 remains separate. All 52 map slots per ECU and old candidate/frontier records retained in private archives.

## D. R6 symbolic implementation and corrected evidence

See [R6 substage evidence](R6_STAGE_EVIDENCE.md) for stages 1–19, dependencies, limitations and remaining work. R6 is administratively closed, not passed. The active operand handoff is [352 IDs](r6_r7_operand_handoff.json) and [closure/obligations](R6_CLOSURE_R7_HANDOFF.md). Never count earlier candidate gains as new globally proven operands.

## E. Reuse and publication boundary

All original R1–R6 research packages are indexed by exact SHA-256, including earlier ADX/XDF/XDL research and comparison work. Archive index is for private reconstruction; it is not a redistribution of the raw data. Public summaries and generic independently authored methods can be reused only within their stated model scope. Do not merge prior archives or install old experiments into operational code. Historical results, full instruction dumps, detailed proprietary maps, ROM and XDF/ADX/XDL are kept local. No claims of full independent source/CPU verification are made.

Before any promotion, reconcile exact source hash, instruction location, assumptions, counterexamples, solver/CPU evidence and applicability. No modification of verified wiring, diagnostic catalogue, target-935, vehicle-connection or electrical safety gates.
