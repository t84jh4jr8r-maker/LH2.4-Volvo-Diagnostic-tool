"""Read-only verification of two locally supplied research ROM images."""
import argparse
import hashlib
import json
from pathlib import Path

SIZE = 32768
EXPECTED = ("df5476943aad1b10d5e6dbbfb39481c0417544c5",
            "ffcf6d3391e204ebe4ebbae21a2fe3ecc61170d7")

def git_blob_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def read_image(path, expected):
    with Path(path).open("rb") as f:
        data = f.read(SIZE + 1)
    if len(data) != SIZE or git_blob_sha(data) != expected:
        raise ValueError("wrong image size or Git blob identity")
    return data

def summarize(a, b):
    if len(a) != SIZE or len(b) != SIZE:
        raise ValueError("invalid image size")
    return {
        "different_byte_count": sum(x != y for x, y in zip(a, b)),
        "both_flag_zero": all(x[0x37F9] == 0 for x in (a, b)),
        "both_adder_all_zero": all(not any(x[0x3CD4:0x3CE5]) for x in (a,b)),
        "both_secondary_all_zero": all(not any(x[0x6532:0x6543]) for x in (a,b)),
        "dtc_table_equal": a[0x3888:0x3888+75] == b[0x3888:0x3888+75],
        "dtc_flags_equal": a[0x38CE:0x38DE] == b[0x38CE:0x38DE],
        "dtc_213_triplet_present": all(bytes((2,1,3)) in x[0x3888:0x3888+69] for x in (a,b)),
        "vehicle_verified": False,
        "semantic_mapping_verified": False,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v1010205")
    parser.add_argument("v1010307")
    args = parser.parse_args()
    a, b = (read_image(path, expected) for path, expected in
            zip((args.v1010205, args.v1010307), EXPECTED))
    print(json.dumps(summarize(a, b), indent=2))

if __name__ == "__main__":
    main()
