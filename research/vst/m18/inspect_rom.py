"""Inspect static menu structures of a caller-supplied VST M18 ROM."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path


ROM_SIZE = 65_536
M18_SHA256 = "6f623e9e5d4b494b50eba235ee144461a4d2d9697455ca026f32bd519c0f283e"
POINTER_SIZE = 3
LCD_RECORD_SIZE = 10
SCREEN_RECORD_SIZE = 24
KEY_COUNT = 9
CALLBACK_ROW_SIZE = KEY_COUNT * POINTER_SIZE


@dataclass(frozen=True)
class Layout:
    lcd_records: int
    menu_start: int
    screen_index: int
    text_lists: int
    text_lists_end: int
    callback_descriptors: range
    candidate_pointer_targets: range


# These bounds describe the Phase 12 interpretation of one exact image.
# All pointer values and records are read from the caller's own image.
M18_LAYOUT = Layout(
    lcd_records=0x16FB,
    menu_start=0x1F11,
    screen_index=0x2ECE,
    text_lists=0x2FBB,
    text_lists_end=0x34C5,
    callback_descriptors=range(0x0938, 0x0AAC, 4),
    candidate_pointer_targets=range(0x232D, 0x2D18),
)


def read_verified_image(path: Path) -> bytes:
    with path.open("rb") as stream:
        image = stream.read(ROM_SIZE + 1)
    if len(image) != ROM_SIZE:
        raise ValueError(f"expected a {ROM_SIZE}-byte raw ROM image")
    if sha256(image).hexdigest() != M18_SHA256:
        raise ValueError("SHA-256 does not match the supported M18 image")
    return image


def word(image: bytes, address: int) -> int:
    if not 0 <= address <= len(image) - 2:
        raise ValueError(f"word outside ROM at {address:#06x}")
    return int.from_bytes(image[address:address + 2], "big")


def pointer(image: bytes, address: int, tag: int) -> int:
    if not 0 <= address <= len(image) - POINTER_SIZE:
        raise ValueError(f"pointer outside ROM at {address:#06x}")
    if image[address] != tag:
        raise ValueError(f"unexpected pointer tag at {address:#06x}")
    target = word(image, address + 1)
    if target >= len(image):
        raise ValueError(f"pointer target outside ROM at {address:#06x}")
    return target


def records(image: bytes, start: int, end: int, size: int) -> range:
    if not 0 <= start < end <= len(image) or (end - start) % size:
        raise ValueError(f"invalid bounds for {size}-byte records")
    return range(start, end, size)


def screen_candidate(image: bytes, address: int, layout: Layout) -> bool:
    record = image[address:address + SCREEN_RECORD_SIZE]
    return (
        record[0] in (0, 1)
        and record[3] in (0, 2)
        and record[6] == record[15] == record[18] == 1
        and record[21] == 2
        and word(record, 7) in layout.candidate_pointer_targets
        and layout.menu_start <= word(record, 22) < layout.screen_index
    )


def summarize_structure(image: bytes, layout: Layout) -> dict[str, int]:
    lcd_records = records(image, layout.lcd_records, layout.menu_start, LCD_RECORD_SIZE)
    records(image, layout.menu_start, layout.screen_index, POINTER_SIZE)
    index_positions = records(image, layout.screen_index, layout.text_lists, POINTER_SIZE)
    text_lists = records(image, layout.text_lists, layout.text_lists_end, POINTER_SIZE)
    indexed = {pointer(image, address, 2) for address in index_positions}
    if len(indexed) != len(index_positions):
        raise ValueError("duplicate screen index entry")

    possible_starts = range(
        layout.menu_start, layout.screen_index - SCREEN_RECORD_SIZE + 1, POINTER_SIZE
    )
    screens = {
        address for address in possible_starts if screen_candidate(image, address, layout)
    }
    if not indexed <= screens:
        raise ValueError("screen index references an unrecognized record")

    screen_tables = {address: pointer(image, address + 21, 2) for address in screens}
    table_starts = set(screen_tables.values())
    if table_starts & screens:
        raise ValueError("callback table starts inside a screen record")

    boundaries = sorted(screens | table_starts | {layout.screen_index})
    next_boundary = dict(zip(boundaries, boundaries[1:]))
    if any(address + SCREEN_RECORD_SIZE > next_boundary[address] for address in screens):
        raise ValueError("overlapping menu records")

    table_rows = {}
    callback_entries = set()
    for address in sorted(table_starts):
        span = next_boundary[address] - address
        if span % CALLBACK_ROW_SIZE:
            raise ValueError(f"incomplete callback table row at {address:#06x}")
        table_rows[address] = span // CALLBACK_ROW_SIZE
        for slot in range(address, next_boundary[address], POINTER_SIZE):
            descriptor = pointer(image, slot, 0)
            if descriptor not in layout.callback_descriptors:
                raise ValueError(f"unexpected callback descriptor at {slot:#06x}")
            callback = word(image, descriptor)
            if callback >= len(image):
                raise ValueError(f"callback entry outside ROM at {descriptor:#06x}")
            callback_entries.add(callback)

    for address in lcd_records:
        descriptor = pointer(image, address, 2)
        text_address = pointer(image, descriptor, 2)
        if image.find(b"\x00", text_address) < 0:
            raise ValueError(f"unterminated text referenced at {address:#06x}")
    for slot in text_lists:
        if pointer(image, slot, 2) not in lcd_records:
            raise ValueError(f"pointer outside LCD record list at {slot:#06x}")
    for address in screens:
        text_list = word(image, address + 4)
        if image[address + 3] != 2 or not layout.text_lists <= text_list < layout.text_lists_end:
            continue
        line_count = word(image, address + 11)
        if text_list not in text_lists or text_list + line_count * POINTER_SIZE > layout.text_lists_end:
            raise ValueError(f"invalid text list at screen {address:#06x}")

    table_slots = sum(table_rows.values()) * KEY_COUNT
    possible_cases = sum(table_rows[table] for table in screen_tables.values()) * KEY_COUNT
    menu_region_bytes = layout.screen_index - layout.menu_start
    classified_menu_bytes = len(screens) * SCREEN_RECORD_SIZE + table_slots * POINTER_SIZE
    return {
        "screen_candidates": len(screens),
        "indexed_screens": len(indexed),
        "lcd_records": len(lcd_records),
        "lcd_line_pointer_slots": len(text_lists),
        "callback_tables": len(table_starts),
        "stored_callback_slots": table_slots,
        "potential_screen_row_key_cases": possible_cases,
        "distinct_callback_entries": len(callback_entries),
        "menu_region_bytes": menu_region_bytes,
        "classified_menu_bytes": classified_menu_bytes,
        "unclassified_menu_bytes": menu_region_bytes - classified_menu_bytes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path, help="local raw 65,536-byte M18 cartridge image")
    args = parser.parse_args()
    try:
        image = read_verified_image(args.rom)
        counts = summarize_structure(image, M18_LAYOUT)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps({"sha256": M18_SHA256, **counts}, indent=2))


if __name__ == "__main__":
    main()
