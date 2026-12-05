#!/usr/bin/env python3
"""I03: conservative, read-only structural comparison of pinned tip variants."""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import ast
import os
from decimal import Decimal

MISSING = object()
SAFETY = {"vehicle_connection_approved", "topology_approved", "runtime_changes",
          "s00_pass", "runtime_enabled", "page_audit_complete", "page_capture_closed",
          "target_status", "verification", "status"}
ELECTRICAL = {"pin", "pins", "wire", "trace", "traces", "path", "nets", "circuits",
              "terminal", "terminals", "value", "unit", "voltage", "resistance",
              "threshold", "address", "polarity", "conditions", "applicability",
              "ecu", "target_module_identity", "pin_records", "electrical_parameters"}
EVIDENCE = {"source", "document", "source_locator", "source_conflicts", "deferred_reaudit",
            "unresolved_items", "record_id", "evidence", "cross_references"}

def unique_object(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key: " + k)
        d[k] = v
    return d

def reject_constant(s):
    raise ValueError("nonstandard JSON constant: " + s)

def parse_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant, parse_float=Decimal)

def canonical(obj):
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, dict):
        return "{" + ",".join(canonical(k) + ":" + canonical(v) for k, v in sorted(obj.items())) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(canonical(v) for v in obj) + "]"
    return json.dumps(obj, ensure_ascii=True, allow_nan=False)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def pointer(parts):
    return "/" + "/".join(str(p).replace("~", "~0").replace("/", "~1") for p in parts) if parts else ""

def summary(obj):
    if obj is MISSING:
        return {"missing": True}
    s = canonical(obj)
    return {"value": obj} if len(s) <= 300 else {"sha256": digest(s.encode()), "json_chars": len(s)}

def classify(parts):
    tokens = set(str(x).lower() for x in parts)
    if tokens & SAFETY:
        return "STATUS_OR_SAFETY"
    if tokens & ELECTRICAL:
        return "TECHNICAL_OR_APPLICABILITY"
    if tokens & EVIDENCE:
        return "EVIDENCE_OR_PROVENANCE"
    return "OTHER"

def list_index(a, b):
    # Only explicit, unique, scalar IDs; never guess correspondence by list position.
    for key in ("id", "pin"):
        def index(seq):
            out = {}
            for x in seq:
                if not isinstance(x, dict) or key not in x or type(x[key]) not in (str, int):
                    return None
                ident = canonical(x[key])
                if ident in out:
                    return None
                out[ident] = x
            return out
        aa, bb = index(a), index(b)
        if aa is not None and bb is not None and (aa or bb):
            return key, aa, bb
    return None

def differences(a, b, parts=()):
    if a is not MISSING and b is not MISSING and canonical(a) == canonical(b):
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from differences(a.get(k, MISSING), b.get(k, MISSING), parts + (k,))
        return
    if isinstance(a, list) and isinstance(b, list):
        keyed = list_index(a, b)
        if keyed:
            key, aa, bb = keyed
            if [k for k in aa if k in bb] != [k for k in bb if k in aa]:
                yield {"pointer": pointer(parts), "kind": "KEYED_ARRAY_REORDER",
                       "category": classify(parts), "before": summary(list(aa)), "after": summary(list(bb))}
            for k in sorted(set(aa) | set(bb)):
                yield from differences(aa.get(k, MISSING), bb.get(k, MISSING), parts + ("@" + key + "=" + k,))
            return
        # Unkeyed arrays may encode wiring order; report whole array rather than guessed matches.
    yield {"pointer": pointer(parts), "kind": "ADDED" if a is MISSING else "REMOVED" if b is MISSING else "CHANGED",
           "category": classify(parts), "before": summary(a), "after": summary(b)}

def relations(left, right, pins, ancestry):
    out = collections.Counter()
    for a, b in itertools.product(left, right):
        aa, bb = pins[a][1], pins[b][1]
        relation = ("SAME_COMMIT" if aa == bb else "LEFT_ANCESTOR_OF_RIGHT" if aa in ancestry[b]
                    else "RIGHT_ANCESTOR_OF_LEFT" if bb in ancestry[a] else "DIVERGED")
        out[relation] += 1
    return dict(sorted(out.items()))

def scan(repo, inventory):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args],
                                       env=dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1"))
    pins = inventory["branch_pins"]
    ancestry = [set(x["commits"]) for x in inventory["inventories"]]
    cache = {}
    def blob(oid):
        if oid not in cache:
            raw = git("cat-file", "blob", oid)
            expected = inventory["blob_metadata"][oid]["sha256"]
            if digest(raw) != expected:
                raise ValueError("blob hash mismatch: " + oid)
            cache[oid] = raw
        return cache[oid]
    counts = collections.Counter()
    categories = collections.Counter()
    rows = []
    for row in inventory["path_variations"]:
        path, variants = row["path"], row["variants"]
        pairs = []
        for left, right in itertools.combinations(variants, 2):
            result = {"left": left, "right": right,
                      "ancestry": relations(left["branches"], right["branches"], pins, ancestry)}
            if left["kind"] != "blob" or right["kind"] != "blob":
                result["classification"] = "NON_BLOB_REVIEW"
            elif left["oid"] == right["oid"]:
                result["classification"] = "SAME_BYTES_MODE_DIFFERS"
            else:
                a, b = blob(left["oid"]), blob(right["oid"])
                if path.lower().endswith(".json") and left["mode"] == right["mode"] == "100644":
                    try:
                        aa, bb = parse_json(a), parse_json(b)
                        ds = list(differences(aa, bb))
                        result["classification"] = "JSON_STRUCTURALLY_EQUAL" if not ds else "JSON_VALUE_DIFFERENCE"
                        result["field_differences"] = ds
                        categories.update(d["category"] for d in ds)
                    except (ValueError, UnicodeError, RecursionError) as e:
                        result["classification"] = "JSON_PARSE_REVIEW"
                        result["error"] = str(e)
                elif path.lower().endswith(".py") and left["mode"] == right["mode"] == "100644":
                    try:
                        same = ast.dump(ast.parse(a), include_attributes=False) == ast.dump(ast.parse(b), include_attributes=False)
                        result["classification"] = "PYTHON_AST_EQUAL_REVIEW_STILL_REQUIRED" if same else "PYTHON_AST_DIFFERS"
                    except (SyntaxError, ValueError, UnicodeError) as e:
                        result["classification"] = "PYTHON_PARSE_REVIEW"
                        result["error"] = str(e)
                else:
                    result["classification"] = "CONTENT_OR_MODE_DIFFERS_REVIEW"
                result["mode_changed"] = left["mode"] != right["mode"]
            counts[result["classification"]] += 1
            pairs.append(result)
        status = ("ABSENCE_ONLY" if len(variants) == 1 else
                  "MULTIPLE_VARIANTS_AND_ABSENCE" if row["absent_branches"] else "MULTIPLE_VARIANTS")
        counts[status] += 1
        rows.append({"path": path, "status": status, "absent_branches": row["absent_branches"],
                     "variants": variants, "pairs": pairs})
    # Group strong, document-scoped identities across paths; no inferred aliases.
    identities = {}
    for entry in inventory["inventories"]:
        for path, mode, kind, oid in entry["entries"]:
            if kind != "blob" or mode != "100644" or not path.endswith(".json"):
                continue
            try:
                obj = parse_json(blob(oid))
            except (ValueError, UnicodeError, RecursionError):
                continue
            if not isinstance(obj, dict):
                continue
            doc = obj.get("document")
            if isinstance(doc, dict) and doc.get("id") and doc.get("pdf_sha256") and type(doc.get("printed_page")) is int:
                key = canonical(["document_page", doc["id"], doc["pdf_sha256"], doc["printed_page"]])
                identities.setdefault(key, set()).add((path, oid))
            if path.startswith("specifications/") and isinstance(obj.get("id"), str) and isinstance(obj.get("records"), list):
                for rec in obj["records"]:
                    if isinstance(rec, dict) and isinstance(rec.get("id"), str):
                        key = canonical(["specification_record", obj["id"], rec["id"]])
                        identities.setdefault(key, set()).add((path, oid))
    cross = [{"identity": json.loads(k), "sources": sorted(v)}
             for k, v in sorted(identities.items()) if len({p for p, _ in v}) > 1]
    return {"schema_version": 1, "branch_pins": pins, "counts": dict(sorted(counts.items())),
            "field_categories": dict(sorted(categories.items())), "path_rows": rows,
            "strong_identity_count": len(identities), "cross_path_identity_candidates": cross,
            "scope": "Pinned tip path variants only. JSON structural equality is not engineering equivalence; AST equality is not runtime proof. Ancestry is evidence of history, not correctness.",
            "checkpoint": {"structural_triage_complete": True, "engineering_conflict_adjudication_complete": False,
                           "semantic_cross_path_review_complete": False, "historical_blob_inventory_complete": False},
            "safety": {"vehicle_connection_approved": False, "topology_approved": False, "s00_pass": False,
                       "runtime_changes": False, "merge_approved": False}}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--inventory", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.output.resolve() == a.inventory.resolve():
        p.error("output must not overwrite inventory")
    report = scan(a.repo, json.loads(a.inventory.read_text()))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(canonical(report) + "\n", encoding="utf-8")
    print(canonical({"counts": report["counts"], "field_categories": report["field_categories"],
                     "strong_identity_count": report["strong_identity_count"],
                     "cross_path_identity_candidates": len(report["cross_path_identity_candidates"]),
                     "paths": len(report["path_rows"])}))

if __name__ == "__main__":
    main()
