#!/usr/bin/env python3
"""I04/I05: deterministic reference baseline and lossless, provenance-bound observations.

No electrical graph is inferred. No source statuses are promoted. In particular,
document scopes, connector alternatives, unresolved items and old gate records
remain attached to their exact source revision.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
from scan_pinned_objects import ENV
from triage_variants import parse_json, canonical
from dispose_pinned_variants import page_parts

PAGE_COMMIT="3bac074785750604dc9e50ddafc0346f004f1d38"
PDF="82c46a45430103c19fefe90f52b70f850a56af787e3c5bf6d5cf49cf39aa34f6"
SAFETY={"vehicle_connection_approved":False,"topology_approved":False,"s00_pass":False,
        "runtime_changes":False,"merge_approved":False}
TYPES={
 "component_index":"component_identity","component_inventory":"component_observation",
 "components":"component_observation","fuses":"fuse_observation","ground_points":"ground_observation",
 "pins":"terminal_observation","pin_records":"terminal_observation","terminals":"terminal_observation",
 "terminal_labels":"terminal_observation","tables":"connector_or_table_observation",
 "connector_cavity_drawing":"connector_illustration","circuits":"circuit_observation",
 "nets":"circuit_observation","edges":"drawn_edge_observation","document_edges":"drawn_edge_observation",
 "connections":"connection_observation","signal_groups":"signal_observation",
 "power_paths":"circuit_observation","ground_paths":"circuit_observation",
 "topic_index":"topic_index","section_index":"topic_index","source_conflicts":"source_conflict",
 "unresolved_items":"unresolved_item","deferred_reaudit":"audit_history",
 "cross_references":"cross_reference","offpage_references":"cross_reference",
 "cross_reference_observations":"cross_reference","diagnostic_implications":"diagnostic_observation",
 "diagnostic_notes":"diagnostic_observation","variant_rules":"variant_observation",
 "excluded_endpoints":"excluded_endpoint","operating_panels":"operating_illustration",
 "observations":"document_observation"
}
def digest(b):return hashlib.sha256(b).hexdigest()
def ptr(*parts):return "".join("/"+str(x).replace("~","~0").replace("/","~1") for x in parts)
def resolve(obj,pointer):
    for token in pointer.split("/")[1:]:
        token=token.replace("~1","/").replace("~0","~")
        obj=obj[int(token)] if isinstance(obj,list) else obj[token]
    return obj
def getid(x):
    if isinstance(x,dict):
        for k in ("id","pin","endpoint","topic"):
            if type(x.get(k)) in (str,int): return str(x[k])
    if isinstance(x,str) and re.fullmatch(r"(?:[0-9]+/[0-9]+|C[0-9]+)(?::[^ ]+)?",x):return x
    return None
def source(path,commit,oid,raw):
    return {"path":path,"commit":commit,"blob":oid,"sha256":digest(raw)}
def build(repo,inv,cov,checkpoint,manual,core):
    if inv["branch_pins"]!=cov["branch_pins"]:raise ValueError("pin mismatch")
    if cov["candidate"]["entry_fingerprint_sha256"]!=checkpoint["i03_reconciliation"]["candidate_entry_fingerprint_sha256"]:
        raise ValueError("candidate fingerprint mismatch")
    if not cov["candidate"]["virtual_tree_matches_recorded"]:raise ValueError("candidate tree mismatch")
    pins=inv["branch_pins"]
    page_idx=next(i for i,x in enumerate(pins) if x[1]==PAGE_COMMIT)
    page_entries={p:(m,k,o) for p,m,k,o in inv["inventories"][page_idx]["entries"]}
    bypath=defaultdict(dict)
    for i,v in enumerate(inv["inventories"]):
        for p,m,k,o in v["entries"]:bypath[p].setdefault((m,k,o),[]).append(i)
    cache={}
    def raw(oid):
        if oid not in cache:
            b=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],env=ENV)
            if digest(b)!=inv["blob_metadata"][oid]["sha256"]:raise ValueError("source hash mismatch "+oid)
            cache[oid]=b
        return cache[oid]
    def variants(path):
        return [{"mode":m,"kind":k,"blob":o,"commits":[pins[i][1] for i in indices]}
                for (m,k,o),indices in sorted(bypath[path].items())]
    reviewed={x["path"]:x for x in manual["reviews"]}
    additional={x["page"]:x for x in core["additional_core_candidates"]}
    records=[]; sources={}; pages=[]; specfiles=[]
    def register(path,commit,oid,scope,revision):
        s=source(path,commit,oid,raw(oid))
        sid="src:"+digest(canonical(s).encode())
        sources[sid]=dict(s,scope=scope,revision=revision,reference_only=True)
        return sid
    def emit(sid,obj,pointer,kind,local_id=None,parent=None):
        value=resolve(obj,pointer)
        rid="obs:"+digest(canonical([sid,pointer,kind]).encode())
        records.append({"id":rid,"kind":kind,"source_id":sid,"pointer":pointer,
          "local_id":local_id if local_id is not None else getid(value),"parent_local_id":parent,
          "payload":value,"integration_target_status":"UNVERIFIED",
          "reference_only":True,"runtime_import_approved":False,"electrical_edge_approved":False})
    for n in range(1,172):
        path=f"research/tp3904202/pages/p{n:03}.json"
        mode,kind,oid=page_entries[path]
        if mode!="100644" or kind!="blob":raise ValueError("not ordinary page "+path)
        obj=parse_json(raw(oid))
        doc=obj["document"]
        if doc["printed_page"]!=n or doc["pdf_sha256"]!=PDF or doc["pdf_page_1_based"]!=n+2:
            raise ValueError("page identity mismatch "+path)
        if obj.get("vehicle_connection_approved") is not False or obj.get("runtime_changes") is not False:
            raise ValueError("unexpected page safety status "+path)
        vv=variants(path);oids={v["blob"] for v in vv}; m=reviewed.get(path);extra=additional.get(f"p{n:03}")
        if len(vv)==1:decision="SINGLE_PINNED_PAGE_SOURCE"
        elif n==1:
            assert oids==set(core["toc"]["oids"])
            docs=[parse_json(raw(o)) for o in oids]
            assert len({canonical({k:v for k,v in x.items() if k not in {"record_id","deferred_reaudit"}}) for x in docs})==1
            decision="COMMON_TOC_REFERENCE"
        elif extra:
            assert oid==extra["candidate_core_source_oid"]
            assert oids=={oid,*extra["previous_core_variant_oids"]}
            old=[canonical(page_parts(parse_json(raw(o)))[0]) for o in extra["previous_core_variant_oids"]]
            assert len(set(old))==1 and canonical(page_parts(obj)[0])!=old[0]
            decision="REVIEWED_CORE_REFERENCE_CANDIDATE"
        elif m and m["candidate_oid"]==oid and oids==set(m["reviewed_oids"]):
            decision="REVIEWED_DOCUMENT_REFERENCE_CANDIDATE"
        else:
            parts=[page_parts(parse_json(raw(o))) for o in oids]
            if all(p is not None for p in parts) and len({canonical(p[0]) for p in parts})==1:
                decision="COMMON_CORE_REFERENCE"
            else:decision="UNRESOLVED_VARIANTS_SNAPSHOT_ONLY"
        sid=register(path,PAGE_COMMIT,oid,obj.get("status",{}).get("scope"),obj["record_id"])
        pages.append({"printed_page":n,"pdf_page":n+2,"source_id":sid,"selection":decision,
                      "variants":vv,"audit_selection_approved":False,"target_status":"UNVERIFIED"})
        # Source objects remain retrievable in full. Each top-level field is indexed
        # losslessly; nested connector pin rows are separately indexed when explicit.
        for k,v in obj.items():
            kind=TYPES.get(k,"source_field")
            if isinstance(v,list):
                for i,item in enumerate(v):
                    emit(sid,obj,ptr(k,i),kind)
                    if k=="tables" and isinstance(item,dict) and isinstance(item.get("pins"),list):
                        for j,pin in enumerate(item["pins"]):
                            emit(sid,obj,ptr(k,i,"pins",j),"terminal_observation",parent=getid(item))
            else:
                emit(sid,obj,ptr(k),kind)
    # Use the exact already-tested software candidate entries, not newer branch heads.
    for row in cov["paths"]:
        path=row["path"]
        if not re.fullmatch(r"specifications/[^/]+\.json",path):continue
        entry=row["candidate_entry"]
        if not entry:continue
        mode,kind,oid=entry
        matching=[s for s in row["sources"] if (s["mode"],s["kind"],s["oid"])==(mode,kind,oid)]
        if not matching:raise ValueError("spec source absent "+path)
        # Prefer the tested driveability source when it contains the exact blob.
        s=next((s for s in matching if s["commit"]==cov["candidate"]["left"]),matching[0])
        obj=parse_json(raw(oid))
        if not isinstance(obj.get("records"),list) or not isinstance(obj.get("id"),str):
            raise ValueError("spec schema "+path)
        ids=[r["id"] for r in obj["records"]]
        if len(ids)!=len(set(ids)):raise ValueError("duplicate spec ID")
        sid=register(path,s["commit"],oid,obj["id"],None)
        specfiles.append({"domain":obj["id"],"source_id":sid,"records":len(ids),
                          "variants":variants(path),"selection":"TESTED_OFFLINE_REFERENCE_ONLY"})
        for i,r in enumerate(obj["records"]):
            emit(sid,obj,ptr("records",i),"specification_record",r["id"])
    assert len(pages)==171 and len(specfiles)==16
    assert len({r["id"] for r in records})==len(records)
    # Check every emitted record against its source blob, preserving null and raw values.
    objs={sid:parse_json(raw(s["blob"])) for sid,s in sources.items()}
    for r in records:
        assert canonical(resolve(objs[r["source_id"]],r["pointer"]))==canonical(r["payload"])
    counts=Counter(r["kind"] for r in records)
    assert counts["component_identity"]==391
    assert sum(1 for r in records if r["kind"]=="topic_index" and sources[r["source_id"]]["path"].endswith("p171.json"))==54
    return {"schema_version":1,"scope":"Pinned documentary reference baseline and tested offline candidate. Raw observations are not electrical topology or actual fitment.",
            "target_profile":{"model_year":1994,"vehicle":"Volvo 940 GL","engine":"B230FB","transmission":"AW",
                              "lh":"0280000935","ezk":"0227400175"},
            "source_pins":pins,"wiring_source_commit":PAGE_COMMIT,"document_sha256":PDF,
            "software_candidate":cov["candidate"],"pages":pages,"specifications":specfiles,
            "all_asset_references":[{"path":r["path"],"candidate_entry":r["candidate_entry"],"sources":r["sources"]} for r in cov["paths"]],
            "sources":sources,"records":records,"safety":SAFETY,
            "summary":{"page_count":len(pages),"page_selections":dict(Counter(p["selection"] for p in pages)),
                       "specification_domains":len(specfiles),"asset_paths":len(cov["paths"]),
                       "source_occurrences":cov["summary"]["source_occurrences"],"source_documents":len(sources),
                       "observation_count":len(records),"kind_counts":dict(sorted(counts.items())),
                       "approved_electrical_edges":0,"approved_runtime_records":0}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","inventory","coverage","checkpoint","manual","core","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    inputs=(a.inventory,a.coverage,a.checkpoint,a.manual,a.core)
    if a.output.resolve() in {x.resolve() for x in inputs}:p.error("output cannot overwrite source")
    r=build(a.repo,*[json.loads(x.read_text()) for x in inputs])
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(canonical(r)+"\n",encoding="utf-8")
    print(canonical(r["summary"]))
if __name__=="__main__":main()
