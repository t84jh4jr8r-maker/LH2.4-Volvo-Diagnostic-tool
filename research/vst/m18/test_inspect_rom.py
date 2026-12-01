from pathlib import Path

import pytest

from research.vst.m18.inspect_rom import Layout, read_verified_image, summarize_structure


def fixture() -> tuple[bytearray, Layout]:
    layout = Layout(38, 48, 126, 129, 132, range(8, 12, 4), range(176, 177))
    data = bytearray(256)
    data[8:10] = (240).to_bytes(2, "big")
    data[38:41] = bytes([2, 0, 140])
    data[140:143] = bytes([2, 0, 143])
    data[143:151] = b"fixture\x00"

    for address in (48, 99):
        data[address] = 1
        data[address + 3:address + 9] = bytes([2, 0, 129, 1, 0, 176])
        data[address + 11:address + 13] = bytes([0, 1])
        data[address + 15] = 1
        data[address + 18:address + 24] = bytes([1, 0, 200, 2, 0, 72])

    data[72:99] = bytes([0, 0, 8]) * 9
    data[126:132] = bytes([2, 0, 48, 2, 0, 38])
    return data, layout


def test_counts_shared_table_once_but_counts_both_screens() -> None:
    data, layout = fixture()
    assert summarize_structure(bytes(data), layout) == {
        "screen_candidates": 2,
        "indexed_screens": 1,
        "lcd_records": 1,
        "lcd_line_pointer_slots": 1,
        "callback_tables": 1,
        "stored_callback_slots": 9,
        "potential_screen_row_key_cases": 18,
        "distinct_callback_entries": 1,
        "menu_region_bytes": 78,
        "classified_menu_bytes": 75,
        "unclassified_menu_bytes": 3,
    }


def test_rejects_pointer_outside_callback_descriptor_table() -> None:
    data, layout = fixture()
    data[74] = 9
    with pytest.raises(ValueError, match="unexpected callback descriptor"):
        summarize_structure(bytes(data), layout)


def test_rom_file_must_match_size_and_sha256(tmp_path: Path) -> None:
    path = tmp_path / "wrong.bin"
    path.write_bytes(bytes(17))
    with pytest.raises(ValueError, match="65[0-9]+-byte"):
        read_verified_image(path)
    path.write_bytes(bytes(65_536))
    with pytest.raises(ValueError, match="SHA-256"):
        read_verified_image(path)
