# TPS host test report — 2026-12-02

Tested source commit: `a838dc065ceef5618ea180de9b77fd28ed96ae7a`.
Direct clone was unavailable due to DNS in the local runtime. The three Python files were reconstructed locally and their Git blob SHA-1 hashes matched the remote tree exactly:

- `research/tps/audit_rom.py`: `7ccdeeec3443f97069263443a8031dd9a8704811`
- `research/tps/tps_diagnostics.py`: `6acc2d5e96e16fba89858ef34d51cdc307627efe`
- `tests/test_tps_research.py`: `44890264566ee31cc47f8498b91692e01e7f611a`

Command: `python -m unittest discover -s tests -p test_tps_research.py -v`

Result: 7 tests passed (identity gate, loading, reference states, synthetic ROM, shared net, uncertainty, WOT policy). Host-only synthetic tests; full repository regression suite not run. No bench or vehicle validation and no vehicle connection approval.
