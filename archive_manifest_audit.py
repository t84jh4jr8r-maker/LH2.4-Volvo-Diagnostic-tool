"""Check supplied split archives against a source manifest without extracting files."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def _digest(stream):
    checksum = sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        checksum.update(chunk)
    return checksum.hexdigest()


def audit(manifest, archives):
    expected = defaultdict(dict)
    for name, entry in manifest["original_files"].items():
        expected[entry["archive"]][name] = entry
    for part in manifest.get("split_pdf", {}).get("parts", []):
        expected[part["archive"]][part["pdf"]] = part

    status = {name: {"status": "NOT_SUPPLIED"} for name in manifest["archives"]}
    source = manifest["source"]
    status[source] = {"status": "NOT_SUPPLIED"}
    for path in archives:
        number, _, filename = path.name.partition("-")
        name = filename if number.isascii() and number.isdecimal() else path.name
        if name not in status or status[name]["status"] != "NOT_SUPPLIED":
            raise ValueError(f"unexpected or duplicate archive: {path.name}")
        if name == source:
            with path.open("rb") as stream:
                match = _digest(stream) == manifest["source_sha256"]
            status[name] = {"status": "MATCH" if match else "DIFFERENT"}
            continue

        members = expected[name]
        metadata = manifest["archives"][name]
        with ZipFile(path) as archive:
            entries = [item for item in archive.infolist() if not item.is_dir()]
            actual = {item.filename: item for item in entries}
            matches = 0
            bad_members = []
            for filename, entry in members.items():
                if filename not in actual:
                    continue
                with archive.open(actual[filename]) as stream:
                    same = _digest(stream) == entry["sha256"]
                if same and ("bytes" not in entry or actual[filename].file_size == entry["bytes"]):
                    matches += 1
                else:
                    bad_members.append(filename)
            exact = (
                matches == len(members) == len(actual) == len(entries) == metadata["files"]
                and path.stat().st_size == metadata["bytes"]
            )
        status[name] = {
            "status": "MATCH" if exact else "DIFFERENT",
            "verified_members": matches,
            "missing_members": sorted(members.keys() - actual.keys()),
            "unexpected_members": sorted(actual.keys() - members.keys()),
            "different_members": sorted(bad_members),
        }
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archives", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        results = audit(json.loads(args.manifest.read_text(encoding="utf-8")), args.archives)
    except (OSError, ValueError, KeyError, BadZipFile) as error:
        parser.exit(1, f"archive audit: {error}\n")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(entry["status"] == "DIFFERENT" for entry in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
