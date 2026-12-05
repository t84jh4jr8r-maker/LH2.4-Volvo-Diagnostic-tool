#!/usr/bin/env python3
"""Map every pinned source occurrence against the tested offline candidate.

Retained references are not claims of integration or electrical validation.
No source branch, working tree, or runtime configuration is modified.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
from scan_pinned_objects import ENV

def reconcile(repo, inventory, checkpoint, resolution):
    def git(*args, **kwargs):
        return subprocess.check_output(["git","-C",str(repo),*args],env=ENV,**kwargs)
    c=checkpoint["i03_core_bundle"]["combined_candidate"]
    if c["conclusion"]!="success":
        raise ValueError("candidate evidence not successful")
    # Recreate the virtual merge; do not rely on an unreachable historical tree.
    p=subprocess.run(["git","-C",str(repo),"merge-tree","--write-tree","--messages",
                      c["left"],c["right"]],env=ENV,capture_output=True,check=False)
    lines=p.stdout.decode().splitlines()
    if p.returncode!=1 or not lines:
        raise ValueError("unexpected virtual merge result")
    stage=[s for s in lines if len(s.split("\t",1))==2 and s.split("\t",1)[0].split()[-1:] in (["1"],["2"],["3"])]
    expected=[
        "100644 c7a8496ce6d15bf00ad7b75d7236c5774a47d347 1\tresearch/rsr/test_research.py",
        "100644 2309bb824fb60368bc9f986b989ca56866c87771 2\tresearch/rsr/test_research.py",
        "100644 f069944b5c15a096ed368002e02bc076944181ba 3\tresearch/rsr/test_research.py"]
    if sorted(stage)!=sorted(expected):
        raise ValueError("unexpected conflict stages")
    tree=lines[0]
    # Conflict marker labels may vary by Git version; non-conflicting entries must match
    # the recorded tested tree when it is available. The resolution is independently pinned.
    raw=resolution.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=c["resolution_sha256"]:
        raise ValueError("resolution hash mismatch")
    oid=git("hash-object","--stdin",input=raw).decode().strip()
    entries={}
    for row in git("ls-tree","-r","-z","--full-tree",tree).split(b"\0"):
        if not row: continue
        header,path=row.split(b"\t",1)
        entries[path.decode("utf-8","surrogateescape")]=tuple(header.decode().split())
    entries[c["conflict_paths"][0]]=("100644","blob",oid)
    tree_entries=[[p,*v] for p,v in sorted(entries.items())]
    fingerprint=hashlib.sha256(json.dumps(tree_entries,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    source_rows=defaultdict(list)
    branch_rows=[]
    for i,inv in enumerate(inventory["inventories"]):
        counter=Counter()
        for path,mode,kind,blob in inv["entries"]:
            v=(mode,kind,blob)
            cv=entries.get(path)
            state=("EXACT_CANDIDATE_ENTRY" if v==cv else
                   "EXPLICITLY_RECONCILED_TEST_SOURCE" if path==c["conflict_paths"][0] and blob in {x.split()[1] for x in expected} else
                   "SOURCE_VARIANT_RETAINED" if cv else "SEPARATE_RESEARCH_REFERENCE")
            counter[state]+=1
            source_rows[path].append({"branch_index":i,"commit":inv["sha"],"mode":mode,"kind":kind,"oid":blob,"disposition":state})
        branch_rows.append({"branch":inv["branch"],"sha":inv["sha"],"counts":dict(sorted(counter.items()))})
    rows=[]
    for path,refs in sorted(source_rows.items()):
        candidate=entries.get(path)
        rows.append({"path":path,"candidate_entry":candidate,"sources":refs,
                     "reference_only":True,"runtime_import_approved":False})
    assert len(rows)==inventory["counts"]["unique_paths"]
    assert sum(len(r["sources"]) for r in rows)==inventory["counts"]["file_occurrences"]
    extras=sorted(set(entries)-set(source_rows))
    counts=Counter(s["disposition"] for r in rows for s in r["sources"])
    return {"schema_version":1,"branch_pins":inventory["branch_pins"],
            "candidate":{"left":c["left"],"right":c["right"],"virtual_tree":tree,
                         "recorded_conflict_tree":c["conflict_tree"],
                         "resolution_sha256":c["resolution_sha256"],"entry_fingerprint_sha256":fingerprint,
                         "entry_count":len(entries),"tests_evidence_run":c["run_id"],
                         "virtual_tree_matches_recorded":tree==c["conflict_tree"]},
            "counts":dict(sorted(counts.items())),"branch_dispositions":branch_rows,
            "paths":rows,"candidate_only_paths":extras,
            "summary":{"source_paths":len(rows),"source_occurrences":sum(counts.values()),
                       "candidate_paths":len(entries),"source_paths_absent_from_candidate":sum(r["candidate_entry"] is None for r in rows),
                       "candidate_only_paths":len(extras),"source_paths_with_different_variant":sum(any(s["disposition"]=="SOURCE_VARIANT_RETAINED" for s in r["sources"]) for r in rows)},
            "scope":"Exact path, mode, object and tested conflict-resolution references. Nonidentical source variants remain preserved, not adjudicated. No branch merge or runtime selection.",
            "safety":{"vehicle_connection_approved":False,"topology_approved":False,"s00_pass":False,"runtime_changes":False,"merge_approved":False}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","inventory","checkpoint","resolution","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in {x.resolve() for x in (a.inventory,a.checkpoint,a.resolution)}:
        p.error("output cannot overwrite evidence")
    r=reconcile(a.repo,json.loads(a.inventory.read_text()),json.loads(a.checkpoint.read_text()),a.resolution)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(r,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n")
    print(json.dumps({"summary":r["summary"],"counts":r["counts"],"candidate":r["candidate"]},sort_keys=True))
    for b in r["branch_dispositions"]: print("BRANCH",b["branch"],json.dumps(b["counts"],sort_keys=True))
if __name__=="__main__":
    main()
