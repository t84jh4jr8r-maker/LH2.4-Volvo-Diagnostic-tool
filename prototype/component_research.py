"""Analyze recorded measurements against the Volvo 940 component research catalog."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from component_observation import claim_value, normalize_part, require_number, result
from component_edges import cps_polarity, ignition_reference
from component_iac import fan_event, iac_checks
from component_sensors import ect_capture, ect_reference, maf_reference
from rom_reference import load_rom, require_rom
from specifications import load_catalog


REFERENCE_ROM_SHA256 = {
    "5a9b964098a58b5319dcad477bf9b439ee1da2c72311a41913320214c9b6c40c",
    "052da0f01d06f6427e23d2a35a0fe3cb768627a907337e97eff419b9eb1a4462",
}
ANALYZERS = {
    "ect": ect_reference,
    "ect_capture": ect_capture,
    "iac": iac_checks,
    "cps": cps_polarity,
    "ignition": ignition_reference,
    "maf": maf_reference,
    "fan_event": fan_event,
}


def target_profile():
    target = claim_value("vehicle_b230fb", "vehicle_b230fb_owner_profile")
    return {
        "model_year": target["model_year"], "vehicle": f'{target["make"]} {target["model"]}',
        "engine": target["engine"], "transmission": target["transmission"].split()[0],
        "lh": target["fuel_ecu"], "ezk": target["ignition_ecu"],
    }


def load_db():
    """Display R9 claims through their existing specification records."""
    catalog = load_catalog()
    claims = [
        record for document in catalog.values() for record in document["records"]
        if record.get("r9_claim_ids")
    ]
    parts = next(record["value"] for record in catalog["vehicle_b230fb"]["records"]
                 if record["id"] == "vehicle_b230fb_r9_part_families")
    return {"parts": parts, "claims": claims, "vehicle_connection_approved": False}


def part_reference(part):
    key = normalize_part(part)
    catalog = load_db()
    hits = [
        family for family in catalog["parts"]
        if key is not None and any(
            normalize_part(number) == key
            for category in ("bosch", "volvo", "cross_reference")
            for number in family.get(category, [])
        )
    ]
    components = {family["component"] for family in hits}
    claims = [record for record in catalog["claims"] if record.get("r9_component") in components]
    return result("REFERENCE_ONLY" if hits else "NOT_TESTED", parts=hits, claims=claims)


def timer_candidate(record=None, rom=None):
    """Calculate timing under explicit assumptions, checking supplied file identity separately."""
    if record is None:
        record = {}
    if not isinstance(record, dict):
        raise ValueError("rom_timer must be an object")
    assumptions = claim_value("iac", "iac_r9_iac_timer")
    clock = require_number(record.get("assumed_clock_hz", assumptions["assumed_clock_hz"]),
                           "timer clock", 1)
    divider = require_number(record.get("assumed_divider", assumptions["assumed_divider"]),
                             "timer divider", 1)
    stopped = require_number(record.get("assumed_stopped_cycles", assumptions["assumed_dead_cycles"]),
                             "timer stopped cycles", 0)
    ticks, counts = assumptions["ticks"], assumptions["counter"]
    oscillator_cycles = (ticks + stopped) * counts * divider
    out = result(
        "CALCULATED", timer_ticks=ticks, assumed_stopped_cycles=stopped, assumed_clock_hz=clock,
        assumed_divider=divider, counts=counts, candidate_period_us=oscillator_cycles * 1e6 / clock,
        candidate_frequency_hz=clock / oscillator_cycles, reference_image_match=False,
        vector_matches_candidate=False,
        installed_rom_verified=False, physical_clock_verified=False, output_path_verified=False,
        diagnostic_threshold_enabled=False, source_ids=["iac_r9_iac_timer"],
    )
    if rom is not None:
        require_rom(rom)
        digest = sha256(rom).hexdigest()
        # 0x02 is the 8051 LJMP opcode. Inspect the caller's file without embedding its code.
        vector_matches = rom[0x000B] == 0x02 and int.from_bytes(rom[0x000C:0x000E], "big") == 0x04E4
        out.update(rom_sha256=digest, reference_image_match=digest in REFERENCE_ROM_SHA256,
                   vector_matches_candidate=vector_matches)
        if not (out["reference_image_match"] and vector_matches):
            out["status"] = "UNVERIFIED_ROM"
    return out


def analyze(data, rom=None):
    if not isinstance(data, dict):
        raise ValueError("component_research must be an object")
    profile = target_profile()
    if data.get("profile") != profile:
        return result("NOT_TESTED", reason="TARGET_PROFILE_MISMATCH")
    unknown = data.keys() - {"profile", "rom_timer", "parts", "provenance"} - ANALYZERS.keys()
    if unknown:
        raise ValueError("unknown component research inputs: " + ", ".join(sorted(unknown)))
    provenance = data.get("provenance", "undeclared")
    if provenance not in ("synthetic", "recorded", "undeclared"):
        raise ValueError("component research provenance must be synthetic, recorded or undeclared")
    analyses = {}
    for name, function in ANALYZERS.items():
        if name in data:
            if not isinstance(data[name], dict):
                raise ValueError(f"{name} must be an object")
            analyses[name] = function(data[name])
    if "rom_timer" in data:
        analyses["rom_timer"] = timer_candidate(data["rom_timer"], rom)
    report = result(profile=profile, analyses=analyses, input_provenance=provenance,
                    capture_evidence="SIMULATED" if provenance == "synthetic" else "UNVERIFIED")
    if "parts" in data:
        parts = data["parts"]
        if not isinstance(parts, list) or any(not isinstance(part, str) for part in parts):
            raise ValueError("parts must be an array of part number strings")
        report["parts"] = [part_reference(part) for part in parts]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path)
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--part")
    view.add_argument("--catalog", action="store_true")
    parser.add_argument("--rom", type=Path, help="optional caller-supplied 32 KiB ROM image")
    args = parser.parse_args()
    if args.input is None and not (args.catalog or args.part is not None):
        parser.error("provide input, --part or --catalog")
    if (args.catalog or args.part is not None) and (args.input is not None or args.rom is not None):
        parser.error("--part and --catalog do not read input or ROM files")
    try:
        if args.catalog:
            report = load_db()
        elif args.part is not None:
            report = part_reference(args.part)
        else:
            data = json.loads(args.input.read_text(encoding="utf-8"))
            report = analyze(data, load_rom(args.rom) if args.rom else None)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"component research: {error}\n")


if __name__ == "__main__":
    main()
