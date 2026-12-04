"""Read and validate the Volvo 940 technical specification catalog."""

from collections import Counter
import json
from pathlib import Path


DOMAINS = (
    "vehicle_b230fb", "lh24_935", "ez116k_175", "cps", "amm", "ect", "iac",
    "tps", "oxygen_sensor", "powerstage", "injectors", "relays", "vst",
    "wiring_1994", "aw_transmission", "electrical_safety",
)
EVIDENCE_STATES = (
    "CONFIRMED", "CALCULATED", "SIMULATED", "BENCH_VERIFIED",
    "VEHICLE_VERIFIED", "UNVERIFIED",
)
TARGET_STATES = ("CONFIRMED", "BENCH_VERIFIED", "VEHICLE_VERIFIED", "UNVERIFIED")
CATALOG_DIR = Path(__file__).resolve().parent


def _has_text_fields(obj, *fields):
    return isinstance(obj, dict) and all(
        isinstance(obj.get(field), str) and obj[field].strip() for field in fields
    )


def load_domain(domain, directory=CATALOG_DIR):
    if domain not in DOMAINS:
        raise ValueError(f"unknown specification domain: {domain}")
    document = json.loads((directory / f"{domain}.json").read_text(encoding="utf-8"))
    # Reject non-finite values in nested ranges and conditions as well as scalars.
    json.dumps(document, allow_nan=False)
    if (not _has_text_fields(document, "id", "title") or document["id"] != domain
            or type(document.get("schema_version")) is not int or document["schema_version"] != 1
            or not isinstance(document.get("records"), list) or not document["records"]):
        raise ValueError(f"{domain}: expected a version 1 domain with records")

    for record in document["records"]:
        if not _has_text_fields(record, "id") or not record["id"].startswith(f"{domain}_"):
            raise ValueError(f"{domain}: every record needs a unique, domain-prefixed id")
        record_id = record["id"]
        if "value" not in record or "unit" not in record:
            raise ValueError(f"{record_id}: value and unit are required")
        if record["unit"] is not None and not _has_text_fields(record, "unit"):
            raise ValueError(f"{record_id}: unit must be text or null")
        if not _has_text_fields(record.get("conditions"), "applicability", "operating_state"):
            raise ValueError(f"{record_id}: applicability and operating state are required")
        if not _has_text_fields(record.get("source"), "title", "locator"):
            raise ValueError(f"{record_id}: source title and locator are required")
        verification = record.get("verification")
        if (not isinstance(verification, dict) or verification.get("status") not in EVIDENCE_STATES
                or verification.get("target_status") not in TARGET_STATES):
            raise ValueError(f"{record_id}: valid evidence status and target status are required")
        if record["value"] is None and verification["target_status"] != "UNVERIFIED":
            raise ValueError(f"{record_id}: unknown values must have UNVERIFIED target status")
        if "sensor_lookup" in record:
            lookup = record["sensor_lookup"]
            if (not _has_text_fields(lookup, "signal", "module", "source_id")
                    or type(lookup.get("pin")) is not int or lookup["pin"] <= 0
                    or not _has_text_fields(record["conditions"], "reference_point")
                    or not (isinstance(record["value"], str) or _has_text_fields(lookup, "display_value"))
                    or not _has_text_fields(record["source"], "revision")):
                raise ValueError(f"{record_id}: incomplete sensor observation")
    counts = Counter(record["id"] for record in document["records"])
    if any(count != 1 for count in counts.values()):
        raise ValueError(f"{domain}: duplicate specification id")
    return document


def load_catalog(directory=CATALOG_DIR):
    return {domain: load_domain(domain, directory) for domain in DOMAINS}


def target_profile():
    """Return the shared offline capture identity for the owner-confirmed vehicle."""
    target = next(record["value"] for record in load_domain("vehicle_b230fb")["records"]
                  if record["id"] == "vehicle_b230fb_owner_profile")
    return {
        "model_year": target["model_year"], "vehicle": f'{target["make"]} {target["model"]}',
        "engine": target["engine"], "transmission": target["transmission"].split()[0],
        "lh": target["fuel_ecu"], "ezk": target["ignition_ecu"],
    }


def sensor_observations(signal=None):
    """Return the existing sensor-query fields from the central catalog."""
    rows = []
    for document in load_catalog().values():
        for record in document["records"]:
            lookup = record.get("sensor_lookup")
            if lookup is None or (signal is not None and lookup["signal"] != signal):
                continue
            source = record["source"]
            conditions = record["conditions"]
            rows.append({
                "signal": lookup["signal"],
                "module": lookup["module"],
                "pin": lookup["pin"],
                "operating_condition": conditions["operating_state"],
                "reference_point": conditions["reference_point"],
                "observation": lookup.get("display_value", record["value"]),
                "target_status": record["verification"]["target_status"],
                "source_id": lookup["source_id"],
                "source_applicability": conditions["applicability"],
                "source_sha256": source["revision"],
                "source_image": source.get("url"),
                "note": record.get("note"),
                "source_citation": f'{source["title"]}, {source["locator"]}',
            })
    return sorted(rows, key=lambda row: (
        row["signal"], row["module"], row["pin"], row["operating_condition"],
    ))
