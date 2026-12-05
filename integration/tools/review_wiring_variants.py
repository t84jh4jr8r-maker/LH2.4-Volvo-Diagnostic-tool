#!/usr/bin/env python3
"""I03: exhaustively compare every pinned wiring variant; retain source and audit limits."""
import argparse
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path
import re
import subprocess
from scan_pinned_objects import ENV
from triage_variants import parse_json, canonical, differences
from dispose_pinned_variants import page_parts, safety_fields

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def revision(obj):
    m=re.fullmatch(r"TP3904202-P(\d+)-R(\d+)",obj.get("record_id",""))
    return tuple(map(int,m.groups())) if m else None

def compare_page(path, variants, objects, preferred_commit, pins):
    records=[]
    for v in variants:
        obj=objects[v["oid"]]
        parts=page_parts(obj)
        r=revision(obj)
        records.append({"oid":v["oid"],"revision":r,"record_id":obj.get("record_id"),
            "document":obj.get("document"),"core_sha256":sha(canonical(parts[0]).encode()) if parts else None,
            "safety_fields":safety_fields(obj),"status":obj.get("status"),
            "unresolved_items":obj.get("unresolved_items"),"source_conflicts":obj.get("source_conflicts"),
            "commits":[pins[i][1] for i in v["branches"]]})
    preferred=[r for r in records if preferred_commit in r["commits"]]
    pairs=[]
    for a,b in itertools.combinations(records,2):
        oa,ob=objects[a["oid"]],objects[b["oid"]]
        pa,pb=page_parts(oa),page_parts(ob)
        pairs.append({"left_oid":a["oid"],"right_oid":b["oid"],
                      "core_deltas":list(differences(pa[0],pb[0])) if pa and pb else None,
                      "safety_deltas":list(differences(a["safety_fields"],b["safety_fields"])),
                      "unresolved_deltas":list(differences(a["unresolved_items"],b["unresolved_items"])),
                      "conflict_deltas":list(differences(a["source_conflicts"],b["source_conflicts"]))})
    if len(preferred)!=1 or any(not r["revision"] or r["core_sha256"] is None for r in records):
        decision="HOLD_SCHEMA_OR_PREFERRED_SOURCE"
    elif any(r["document"]!=preferred[0]["document"] for r in records):
        decision="HOLD_DOCUMENT_IDENTITY"
    elif len({r["core_sha256"] for r in records})==1:
        decision="COMMON_CORE_REFERENCE_AUDIT_UNSELECTED"
    elif preferred[0]["revision"][1]!=max(r["revision"][1] for r in records):
        decision="HOLD_NONLATEST_PREFERRED"
    else:
        decision="CORE_VARIANTS_REVIEW_REQUIRED"
    return {"path":path,"variants":records,"pairs":pairs,"disposition":decision,
            "preferred_oid_for_comparison":preferred[0]["oid"] if len(preferred)==1 else None,
            "selected_runtime_oid":None,"engineering_approved":False}

def main():
    p=argparse.ArgumentParser()
    for n in ("repo","catalogue","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    cat=json.loads(a.catalogue.read_text())
    pins=cat["branch_pins"]
    preferred="3bac074785750604dc9e50ddafc0346f004f1d38"
    paths=[r for r in cat["rows"] if re.fullmatch(r"research/tp3904202/pages/p\d+\.json",r["path"]) and len(r["variants"])>1]
    out=[]
    for row in paths:
        objs={}
        for v in row["variants"]:
            if v["kind"]!="blob": raise ValueError("non-blob page")
            raw=subprocess.check_output(["git","-C",str(a.repo),"cat-file","blob",v["oid"]],env=ENV)
            if sha(raw)!=v["sha256"]: raise ValueError("blob mismatch")
            objs[v["oid"]]=parse_json(raw)
        out.append(compare_page(row["path"],row["variants"],objs,preferred,pins))
    summary={"pages":len(out),"variant_records":sum(len(x["variants"]) for x in out),
             "pair_records":sum(len(x["pairs"]) for x in out),
             "decisions":dict(Counter(x["disposition"] for x in out)),
             "runtime_selection_count":0}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(canonical({"summary":summary,"pages":out,"branch_pins":pins,
                 "scope":"All distinct pinned page blobs; exact pairwise core, safety, unresolved and conflict differences. No source reinspection or electrical approval."})+"\n")
    print(canonical(summary))
    for x in out:
        if x["disposition"]!="COMMON_CORE_REFERENCE_AUDIT_UNSELECTED" or any(p["safety_deltas"] for p in x["pairs"]):
            print("PAGE",x["path"],x["disposition"],[(v["record_id"],v["oid"],v["core_sha256"][:12] if v["core_sha256"] else None) for v in x["variants"]])
            pref=x["preferred_oid_for_comparison"]
            for d in x["pairs"]:
                if pref in (d["left_oid"],d["right_oid"]):
                    print("DELTA",x["path"],d["left_oid"][:9],d["right_oid"][:9],
                          canonical({"core":d["core_deltas"],"safety":d["safety_deltas"]})[:3500])
if __name__=="__main__":
    main()
