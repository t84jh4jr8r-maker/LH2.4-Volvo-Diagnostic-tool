"""Read and compare caller-supplied binaries locally."""

import argparse
import hashlib
import json
from pathlib import Path

ROM_SIZE = 32 * 1024


def require_rom(blob):
    if not isinstance(blob, bytes) or len(blob) != ROM_SIZE:
        raise ValueError("expected 32 KiB bytes")


def load_rom(path):
    with Path(path).open("rb") as stream:
        blob = stream.read(ROM_SIZE + 1)
    require_rom(blob)
    return blob


def load_offsets(path):
    offsets = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(offsets, dict) or any(
        type(offset) is not int or not 0 <= offset < ROM_SIZE for offset in offsets.values()
    ):
        raise ValueError("offsets must be an object mapping names to byte offsets")
    return offsets


def inspect_rom(blob, offsets=None):
    require_rom(blob)
    offsets = {} if offsets is None else offsets
    if not isinstance(offsets, dict) or any(
        not isinstance(name, str) or type(offset) is not int or not 0 <= offset < len(blob)
        for name, offset in offsets.items()
    ):
        raise ValueError("offsets must be an object mapping names to byte offsets")
    return {
        "sha256": hashlib.sha256(blob).hexdigest(),
        "size": len(blob),
        "identity_verified": False,
        "checksum_verified": False,
        "candidate_bytes": {name: blob[offset] for name, offset in offsets.items()},
        "status": "UNVERIFIED_XDF_ADDRESS" if offsets else "UNVERIFIED_IDENTITY",
    }


def compare_roms(a, b, offsets=None):
    first, second = inspect_rom(a, offsets), inspect_rom(b, offsets)
    return {
        "a": first,
        "b": second,
        "different_bytes": sum(left != right for left, right in zip(a, b)),
        "candidate_differences": [
            name for name, value in first["candidate_bytes"].items()
            if value != second["candidate_bytes"][name]
        ],
        "physical_units_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("comparison", nargs="?")
    parser.add_argument("--offsets", help="optional JSON name-to-offset mapping")
    args = parser.parse_args()
    try:
        first = load_rom(args.image)
        offsets = load_offsets(args.offsets) if args.offsets else None
        result = (compare_roms(first, load_rom(args.comparison), offsets)
                  if args.comparison else inspect_rom(first, offsets))
    except (OSError, ValueError) as error:
        parser.exit(1, f"rom reference: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
