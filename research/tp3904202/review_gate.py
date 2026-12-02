"""Deferred evidence review gate. Run after extracting EACH printed page.

python research/tp3904202/review_gate.py 10
python research/tp3904202/review_gate.py 10 --check
python research/tp3904202/review_gate.py --self-test

Default prints a JSON work queue. --check exits 1 while any matching
prior annotation has no review for the current source revision.
This is a candidate detector, not an electrical inference engine.
No ledger or page is modified automatically.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTCOMES = {"NO_NEW_EVIDENCE", "PARTIAL_EVIDENCE", "RESOLVED_DOCUMENT",
            "RESOLVED_PHYSICAL", "CONFLICT"}


def matches(term, source_text):
    return re.search(r"(?<![\w/])" + re.escape(term) + r"(?![\w/])",
                     source_text, re.IGNORECASE) is not None


def source_fields(page):
    # Ignore prior commentary and unresolved annotations to reduce false matches.
    excluded = {"unresolved_items", "next", "diagnostic_notes",
                "diagnostic_requirements", "diagnostic_implications",
                "observability_requirements", "cross_references",
                "sequential_review_disposition", "status"}
    return json.dumps({k: v for k, v in page.items() if k not in excluded},
                      ensure_ascii=False)


def reviewed(entry, page_no, revision):
    for review in entry.get("reviews", []):
        if (review.get("source_page") == page_no
                and review.get("source_revision") == revision
                and review.get("outcome") in OUTCOMES
                and review.get("evidence_locator")
                and review.get("rationale")
                and (review["outcome"] == "NO_NEW_EVIDENCE"
                     or review.get("origin_review_commit"))):
            if (review["outcome"] == "RESOLVED_PHYSICAL"
                    and not review.get("physical_evidence_id")):
                continue
            return True
    return False


def queue(ledger, page, page_no):
    if page["document"]["printed_page"] != page_no:
        raise ValueError("page number mismatch")
    revision = page["record_id"]
    source = source_fields(page)
    due = []
    for entry in ledger["entries"]:
        if entry["origin_page"] >= page_no:
            continue
        reasons = []
        if page_no in entry["trigger_pages"]:
            reasons.append("scheduled_cross_reference")
        reasons.extend("identifier_or_keyword:" + t
                       for t in entry["watch_terms"] if matches(t, source))
        # Even a previously resolved record may be contradicted by a new page.
        if reasons and not reviewed(entry, page_no, revision):
            due.append({"id": entry["id"], "origin_page": entry["origin_page"],
                        "issue": entry["issue"], "current_status": entry["status"],
                        "source_page": page_no, "source_revision": revision,
                        "reasons": reasons,
                        "external_evidence_still_required": entry["external_triggers"]})
    return due


def self_test():
    ledger = {"entries": [
        {"id": "A", "origin_page": 4, "issue": "relay", "trigger_pages": [136],
         "watch_terms": ["2/6"], "external_triggers": ["BENCH"], "status": "OPEN",
         "reviews": []},
        {"id": "B", "origin_page": 9, "issue": "C1", "trigger_pages": [22],
         "watch_terms": ["C1"], "external_triggers": [], "status": "RESOLVED_DOCUMENT",
         "reviews": []}]}
    page = {"record_id": "P022-R0", "document": {"printed_page": 22},
            "components": ["2/6", "C10"]}
    assert {x["id"] for x in queue(ledger, page, 22)} == {"A", "B"}
    page["document"]["printed_page"] = 23
    assert {x["id"] for x in queue(ledger, page, 23)} == {"A"}
    ledger["entries"][0]["reviews"] = [{
        "source_page": 23, "source_revision": "P022-R0", "outcome": "NO_NEW_EVIDENCE",
        "evidence_locator": "p23 drawing", "rationale": "no new contact evidence"}]
    assert queue(ledger, page, 23) == []
    page["record_id"] = "P023-R1"
    assert len(queue(ledger, page, 23)) == 1
    ledger["entries"][0]["reviews"][0].update(
        source_revision="P023-R1", outcome="RESOLVED_PHYSICAL",
        origin_review_commit="example")
    assert len(queue(ledger, page, 23)) == 1
    ledger["entries"][0]["reviews"][0]["physical_evidence_id"] = "bench-example"
    assert queue(ledger, page, 23) == []
    print("6 synthetic assertions passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", type=int, nargs="?")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.page is None or args.page < 1:
        parser.error("printed page required")
    ledger = json.loads((ROOT / "deferred_review.json").read_text(encoding="utf-8"))
    page = json.loads((ROOT / "pages" / f"p{args.page:03d}.json").read_text(encoding="utf-8"))
    result = queue(ledger, page, args.page)
    print(json.dumps({"page": args.page, "pending_reviews": result}, ensure_ascii=False, indent=2))
    return int(args.check and bool(result))


if __name__ == "__main__":
    raise SystemExit(main())
