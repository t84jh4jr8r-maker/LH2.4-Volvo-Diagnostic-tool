#!/usr/bin/env python3
"""Prove exact core equivalence for intermediate revisions; no audit selection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from scan_pinned_objects import ENV
from triage_variants import parse_json, canonical
from dispose_pinned_variants import page_parts
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    m=json.loads(a.manifest.read_text())
    def read(oid):
        return parse_json(subprocess.check_output(["git","-C",str(a.repo),"cat-file","blob",oid],env=ENV))
    for r in m["additional_core_candidates"]:
        old=[read(o) for o in r["previous_core_variant_oids"]]
        new=read(r["candidate_core_source_oid"])
        assert all(x["document"]==new["document"] for x in old)
        core=[canonical(page_parts(x)[0]) for x in old]
        assert len(set(core))==1 and canonical(page_parts(new)[0])!=core[0]
        assert all(x.get("vehicle_connection_approved") is False and x.get("runtime_changes") is False for x in old+[new])
        print("CORE_REFERENCE",r["page"],"previous_variants",len(old),
              "old_core_sha256",hashlib.sha256(core[0].encode()).hexdigest(),
              "new_core_sha256",hashlib.sha256(canonical(page_parts(new)[0]).encode()).hexdigest())
    toc=[read(o) for o in m["toc"]["oids"]]
    assert len({canonical({k:v for k,v in x.items() if k not in {"record_id","deferred_reaudit"}}) for x in toc})==1
    print("TOC_EQUIVALENT",len(toc))
if __name__=="__main__":
    main()
