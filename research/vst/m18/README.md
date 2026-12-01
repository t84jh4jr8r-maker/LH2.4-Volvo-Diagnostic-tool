# Motronic 1.8 VST cartridge structure

This optional offline tool checks static screen, LCD pointer, and callback table relationships in the Motronic 1.8 Volvo System Tester cartridge research image. The interpretation applies to the 65,536-byte M18-920521 image with SHA-256 `6f623e9e5d4b494b50eba235ee144461a4d2d9697455ca026f32bd519c0f283e`. The 1994 B230FB uses LH2.4 Bosch 935 and EZ116K Bosch 175. Its live transport and wiring require evidence specific to those units.

## Run

Supply a local raw cartridge image. The command opens the image read-only and checks its size and SHA-256 before reading the specific layout. Output is aggregate JSON on stdout. The checker inspects pointer relationships and inferred static table boundaries.

```sh
python3 research/vst/m18/inspect_rom.py /path/to/local/M18-920521.bin
```

The matching local image reproduced 88 screen candidates, 79 indexed screens, 207 LCD line records, 430 line-pointer slots, 50 callback tables, 621 stored callback slots, and 83 distinct callback entries. The shared tables account for 963 potential screen/row/key cases. Those are static combinations, and menu reachability and callback behavior remain separate runtime questions. The menu-region classification applies only to the screen records and referenced tables in that region.

The synthetic tests exercise the structure checker and rejection of a different ROM. The repository's development environment provides pytest.

```sh
.venv/bin/python -m pytest -q research/vst/m18
```

## Earlier research archives

The historical Phase 12 execution harness uses `phase12/test_menu.py` with `phase10/phase5/cpu.py` and the local ROM archive. It runs the selected dispatcher until the expected callback entry under explicitly supplied memory state. Callback behavior and physical timing remain separate validation questions.

The historical Phase 12 whole-ROM classification uses `phase12/coverage.py` with `phase12/vst_disasm.py`, the embedded Phase 2 archive's `VST_M18_phase2.asm`, the Phase 3 region CSV, the Phase 2 switches CSV, and the local ROM archive. These inputs and the historical output CSVs and disassembly include restricted ROM bytes, strings, and derived records. They are held in the private source archives. The published checker runs independently of those files and reports aggregate counts only.
