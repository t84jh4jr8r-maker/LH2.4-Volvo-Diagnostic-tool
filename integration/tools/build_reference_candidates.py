#!/usr/bin/env python3
"""Produce a reference-only selection ledger and exact review packets; never merge."""
import argparse
import collections
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
from scan_pinned_objects import ENV
from triage_variants import canonical, parse_json
from dispose_pinned_variants import safety_fields

def pick(row, manual):
    variants=row["variants"]
    ids={v["oid"] for v in variants}
    if len(variants)==1:
        return "SINGLE_VARIANT_REFERENCE",variants[0]["oid"]
    if manual is not None:
        if not set(manual["reviewed_oids"]).issubset(ids):
            raise ValueError("manual review pins missing: "+row["path"])
        if ids==set(manual["reviewed_oids"]) and manual["candidate_oid"] in ids:
            return manual["decision"],manual["candidate_oid"]
        return "HOLD_MANUAL_REVIEW_PARTIAL_OR_APPLICABILITY",None
    if row["disposition"]=="PAGE_AUDIT_VARIANTS_RETAIN":
        return "COMMON_CORE_VARIANTS_RETAIN_NO_AUDIT_SELECTION",None
    return "HOLD_DISTINCT_VARIANTS",None

def build(repo, inventory, triage, catalogue, manual):
    if inventory["branch_pins"]!=triage["branch_pins"] or inventory["branch_pins"]!=catalogue["branch_pins"]:
        raise ValueError("pin mismatch")
    pins=inventory["branch_pins"]
    reviews={r["path"]:r for r in manual["reviews"]}
    if len(reviews)!=len(manual["reviews"]):
        raise ValueError("duplicate manual path")
    old={r["path"]:r for r in triage["path_rows"]}
    cache={}
    def blob(oid):
        if oid not in cache:
            raw=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],env=ENV)
            if hashlib.sha256(raw).hexdigest()!=inventory["blob_metadata"][oid]["sha256"]:
                raise ValueError("blob hash mismatch")
            cache[oid]=raw
        return cache[oid]
    registry=[];packets=[]
    for row in catalogue["rows"]:
        path=row["path"]
        disposition,candidate=pick(row,reviews.get(path))
        candidate_ref=None
        if candidate:
            v=next(v for v in row["variants"] if v["oid"]==candidate)
            candidate_ref={"oid":candidate,"mode":v["mode"],"kind":v["kind"],
                           "commit_refs":[pins[i][1] for i in v["branches"]]}
        registry.append({"path":path,"domain":row["domain"],"disposition":disposition,
                         "reference_candidate":candidate_ref,"variants":row["variants"],
                         "absent_branches":row["absent_branches"],
                         "runtime_import_approved":False,"manual_review":reviews.get(path)})
        safety_change=(row["disposition"]=="PAGE_AUDIT_VARIANTS_RETAIN" and
                       any(not p.get("safety_fields_equal",True) for p in row["pairs"]))
        if row["disposition"] not in ("MULTIPLE_VARIANTS_RETAIN_REVIEW","SPEC_SUPERSET_CANDIDATE_RETAIN") and not safety_change:
            continue
        diffs=[]
        for pair in row["pairs"]:
            a,b=pair["left_oid"],pair["right_oid"]
            left=next(v for v in row["variants"] if v["oid"]==a)
            right=next(v for v in row["variants"] if v["oid"]==b)
            record=dict(pair)
            if left["kind"]==right["kind"]=="blob":
                raw_a,raw_b=blob(a),blob(b)
                if path.endswith(".json"):
                    try:
                        aa,bb=parse_json(raw_a),parse_json(raw_b)
                        sa,sb=safety_fields(aa),safety_fields(bb)
                        record["safety_deltas"]=[{"field":k,"left_present":k in sa,
                            "right_present":k in sb,"left":sa.get(k),"right":sb.get(k)}
                            for k in sorted(set(sa)|set(sb)) if k not in sa or k not in sb or canonical(sa[k])!=canonical(sb[k])]
                    except (ValueError,UnicodeError,RecursionError):
                        record["safety_deltas_unparsed"]=True
                try:
                    ta,tb=raw_a.decode("utf-8"),raw_b.decode("utf-8")
                    if "\0" in ta or "\0" in tb:
                        raise ValueError("binary")
                    record["unified_diff"]="".join(difflib.unified_diff(ta.splitlines(True),tb.splitlines(True),
                                         fromfile=a+":"+path,tofile=b+":"+path,n=3))
                except (ValueError,UnicodeError):
                    record["binary_review_required"]=True
            diffs.append(record)
        packets.append({"path":path,"domain":row["domain"],"decision":disposition,
                        "candidate_oid":candidate,"manual_review":reviews.get(path),
                        "safety_field_variation":safety_change,"pair_details":diffs,
                        "structural_triage":old.get(path),"engineering_approved":False})
    if set(reviews)-{x["path"] for x in registry}:
        raise ValueError("manual review references unknown paths")
    assert len(registry)==431 and len(packets)==55
    assert sum(len(v["branches"]) for r in registry for v in r["variants"])==2849
    assert all(not r["runtime_import_approved"] for r in registry)
    summary={"reference_registry_paths":len(registry),"targeted_packets":len(packets),
             "targeted_decisions":dict(collections.Counter(x["decision"] for x in packets)),
             "registry_decisions":dict(collections.Counter(x["disposition"] for x in registry)),
             "manual_reviews":len(reviews),"targeted_safety_paths":sum(x["safety_field_variation"] for x in packets),
             "runtime_import_approved_count":0}
    return {"schema_version":1,"summary":summary,"branch_pins":pins,"registry":registry,"review_packets":packets,
            "scope":"Reference-only candidate ledger. Manual comparisons cover exact listed blobs only. Other variants remain on hold. No electrical, semantic or runtime approval.",
            "safety":{"vehicle_connection_approved":False,"topology_approved":False,"s00_pass":False,
                      "runtime_changes":False,"merge_approved":False}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","inventory","triage","catalogue","manual","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in {x.resolve() for x in (a.inventory,a.triage,a.catalogue,a.manual)}:
        p.error("output must not overwrite source")
    r=build(a.repo,*[json.loads(x.read_text()) for x in (a.inventory,a.triage,a.catalogue,a.manual)])
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(canonical(r)+"\n",encoding="utf-8")
    print(canonical(r["summary"]))
    for x in r["review_packets"]:
        print("DECISION",x["path"],x["decision"],
              "SAFETY" if x["safety_field_variation"] else "",
              "PAIRS",len(x["pair_details"]))
if __name__=="__main__":
    main()
