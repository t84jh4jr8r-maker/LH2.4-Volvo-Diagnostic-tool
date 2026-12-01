"""Compare the MAF workbook's raw column with caller-supplied LH 935 images."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
AMM_OFFSET = 0x3A37
ROM_SIZE = 32768


def _column_b(row):
    column = 1
    for cell in row:
        if cell.tag not in (TABLE + "table-cell", TABLE + "covered-table-cell"):
            continue
        end = column + int(cell.get(TABLE + "number-columns-repeated", "1"))
        if column <= 2 < end:
            value = int(cell.get(OFFICE + "value", ""))
            if 0 <= value <= 255:
                return value
            raise ValueError("Sheet2 column B contains a value outside byte range")
        column = end
    raise ValueError("Sheet2 column B is missing")


def read_reference(workbook):
    with ZipFile(workbook) as archive:
        sheets = ElementTree.fromstring(archive.read("content.xml"))
    sheet = next((table for table in sheets.iter(TABLE + "table")
                  if table.get(TABLE + "name") == "Sheet2"), None)
    if sheet is None:
        raise ValueError("workbook is missing Sheet2")
    row_number = 1
    values = bytearray()
    for row in sheet.iter(TABLE + "table-row"):
        next_row = row_number + int(row.get(TABLE + "number-rows-repeated", "1"))
        overlap = min(next_row, 269) - max(row_number, 13)
        if overlap > 0:
            values.extend([_column_b(row)] * overlap)
        if next_row >= 269:
            break
        row_number = next_row
    if len(values) != 256:
        raise ValueError("workbook must contain values in Sheet2 B13:B268")
    return bytes(values)


def compare(workbook, images):
    reference = read_reference(workbook)
    compared = []
    for path in images:
        rom = path.read_bytes()
        if len(rom) != ROM_SIZE:
            raise ValueError(f"{path.name}: expected a 32 KiB image")
        region = rom[AMM_OFFSET:AMM_OFFSET + len(reference)]
        compared.append({
            "file": path.name,
            "sha256": sha256(rom).hexdigest(),
            "matching_bytes": sum(a == b for a, b in zip(reference, region)),
            "matches_reference": region == reference,
        })
    return {
        "workbook_sha256": sha256(workbook.read_bytes()).hexdigest(),
        "reference": "Sheet2 B13:B268",
        "reference_sha256": sha256(reference).hexdigest(),
        "image_offset": f"0x{AMM_OFFSET:04X}",
        "bytes_compared_per_image": len(reference),
        "images": compared,
        "image_identity_verified": False,
        "flow_calibration_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("images", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.workbook, args.images), indent=2))
    except (OSError, ValueError, KeyError, BadZipFile, ElementTree.ParseError) as error:
        parser.exit(1, f"MAF reference: {error}\n")


if __name__ == "__main__":
    main()
