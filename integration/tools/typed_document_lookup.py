#!/usr/bin/env python3
"""Typed document lookup, not a conductive graph. No cross-profile endpoint joining."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
from scan_pinned_objects import ENV
from triage_variants import parse_json, canonical
from build_reference_baseline import resolve, digest

# Only printed identifiers; no synonym guessing, cavity aliasing or numeric coercion.
ID=r"(?:[0-9]+/[0-9]+|[CD][0-9]+)"
ID_RE=re.compile(r"(?<![A-Za-z0-9_/])"+ID+r"(?![A-Za-z0-9_/])")
EXACT=re.compile(r"^"+ID+r"$")
ENDPOINT=re.compile(r"^("+ID+r")(?:[ ]+([A-Z]))?:([A-Za-z0-9+/-]+(?::[A-Za-z0-9+/-]+)*)$")
ECU_CONTEXT={22:("4/23","NA_LH24_DOCUMENT"),24:("4/23","TURBO_LH24_DOCUMENT"),
             34:("4/10","NA_EZK_DOCUMENT"),36:("4/10","TURBO_EZK_DOCUMENT")}
FW=[
 ("research/ect/firmware_evidence.json","0dbe0caa6c7da22b27aaf288e17d71cb52d66eec","f23b34115b30c2de9d4c00dd528dbedbb9372a79","ECT_STATIC_REFERENCE"),
 ("research/knock/firmware_evidence.json","a305a1016b3efcd06db15e1b21d61516ae6b1742","3465b470d2b6623c5227da4283503561fcd21245","EZK_COMPARATIVE_REFERENCE"),
 ("research/tps/tps_firmware_evidence.json","a69ae0dad9a9d52d9d3674f62a3a2cdc12cbdcd2","50859f57a73c1fbd78648be8a9a6a7e6d518bcf2","LH935_IMAGE_REFERENCE"),
 ("research/lh24/928_pcb/offline_semantics_r03.json","40fe4ecfbed0f0bac7862d9b8ca7ecbc2e3e5acd","0b2b7ca8d1b9ab35c209d74b4895c7dbf2a8eeae","LH928_COMPARATIVE_ONLY")]
def strict_id(x):
    return x if isinstance(x,str) and EXACT.fullmatch(x) else None
def endpoint(x):
    if not isinstance(x,str):return None
    m=ENDPOINT.fullmatch(x)
    if not m:return None
    return {"component":m[1],"block":m[2],"terminal":m[3],"raw":x}
def mentions(value):
    # Mentions are lexical references only, including negative and historical statements.
    if isinstance(value,str):return set(ID_RE.findall(value))
    if isinstance(value,list):return set().union(*(mentions(v) for v in value)) if value else set()
    if isinstance(value,dict):return mentions(list(value.values()))
    return set()
def make_terminal(parent,pin,block=None):
    if not strict_id(parent) or type(pin) not in (str,int):return None
    s=str(pin)
    if not re.fullmatch(r"[A-Za-z0-9+/-]+(?::[A-Za-z0-9+/-]+)*",s):return None
    return endpoint(parent+(" "+block if block else "")+":"+s)
def exact_edge(v):
    if isinstance(v,dict) and "a" in v and "b" in v:
        return endpoint(v["a"]),endpoint(v["b"]),v.get("wire")
    if isinstance(v,list) and len(v)==3:
        return endpoint(v[0]),endpoint(v[2]),v[1]
    return None,None,None
def build(repo,baseline):
    if any(baseline["safety"].values()):raise ValueError("unsafe baseline")
    source=baseline["sources"]
    page_by_source={p["source_id"]:p["printed_page"] for p in baseline["pages"]}
    records={r["id"]:r for r in baseline["records"]}
    by_source_ptr=defaultdict(list)
    for r in records.values():by_source_ptr[(r['source_id'],r['pointer'])].append(r)
    contexts={}
    for r in records.values():
        if r["pointer"]=="/connector" and isinstance(r["payload"],dict):
            contexts[r["source_id"]]=strict_id(r["payload"].get("id"))
    entities=[]; edges=[]; xrefs=[]; terms=defaultdict(list); index=defaultdict(lambda:{"identity":[],"mention":[],"terminal":[]})
    def add_term(r,e,context,relation):
        if e is None:return
        sid=r["source_id"]
        # Scope identity includes the source document and observation, never only a printed pin.
        t={"record_id":r["id"],"source_id":sid,"page":page_by_source.get(sid),
           "context":context,"endpoint":e,"relation":relation,
           "scope_key":digest(canonical([sid,context,e["raw"],r["id"],relation]).encode()),
           "target_status":"UNVERIFIED","electrical_edge_approved":False}
        terms[e["raw"]].append(t)
        index[e["component"]]["terminal"].append(r["id"])
    for r in records.values():
        sid=r["source_id"]; page=page_by_source.get(sid); v=r["payload"]; kind=r["kind"]; ptr=r["pointer"]
        if not r["reference_only"] or r["runtime_import_approved"] or r["electrical_edge_approved"]:raise ValueError("unsafe observation")
        identity=None
        if kind in {"component_identity","component_observation","ground_observation","fuse_observation","connector_or_table_observation"} or ptr=="/connector":
            identity=strict_id(v.get("id") if isinstance(v,dict) else v)
        if identity:
            row={"record_id":r["id"],"source_id":sid,"printed_page":page,"identifier":identity,
                 "kind":kind,"label":v.get("label") if isinstance(v,dict) else None,
                 "source_profile":v.get("profile") if isinstance(v,dict) else None,
                 "target_status":"UNVERIFIED"}
            entities.append(row);index[identity]["identity"].append(r["id"])
        # Keep all contextual mentions separate from explicit identity and terminal records.
        for name in mentions(v):index[name]["mention"].append(r["id"])
        if kind=="terminal_observation" and isinstance(v,dict):
            par=r.get("parent_local_id")
            profile=None
            if par:
                # Profile from exact enclosing table, not another table with the same connector.
                tableptr=ptr.rsplit("/pins/",1)[0]
                table=next((a["payload"] for a in by_source_ptr.get((sid,tableptr),[]) if isinstance(a["payload"],dict)),{})
                profile=table.get("profile")
            elif ptr.startswith("/pins/"):par=contexts.get(sid)
            elif ptr.startswith("/pin_records/") and page in ECU_CONTEXT:par,profile=ECU_CONTEXT[page]
            add_term(r,make_terminal(par,v.get("pin")),{"profile":profile,"table":tableptr if r.get("parent_local_id") else None},"PRINTED_PIN_RECORD")
        if kind=="drawn_edge_observation":
            a,b,w=exact_edge(v)
            if a and b:
                edges.append({"record_id":r["id"],"source_id":sid,"printed_page":page,"a":a,"b":b,
                              "wire_raw":w,"condition_raw":v.get("condition") if isinstance(v,dict) else None,
                              "target_status":"UNVERIFIED","conductivity_inferred":False,"electrical_edge_approved":False})
                add_term(r,a,{"profile":source[sid]["scope"]},"DRAWN_ENDPOINT_A")
                add_term(r,b,{"profile":source[sid]["scope"]},"DRAWN_ENDPOINT_B")
        if kind=="cross_reference" and isinstance(v,dict) and type(v.get("page")) is int and 1<=v["page"]<=171:
            xrefs.append({"record_id":r["id"],"source_id":sid,"from_page":page,"to_page":v["page"],"relationship":"DOCUMENT_CROSS_REFERENCE_ONLY"})
    # Firmware files are imported as exact, separate research evidence envelopes.
    assets={r["path"]:r for r in baseline["all_asset_references"]}; firmware=[]
    for path,commit,oid,scope in FW:
        if not any(s["commit"]==commit and s["oid"]==oid for s in assets[path]["sources"]):raise ValueError("firmware provenance mismatch")
        actual=subprocess.check_output(["git","-C",str(repo),"rev-parse",commit+":"+path],env=ENV).decode().strip()
        if actual!=oid:raise ValueError("firmware commit mismatch")
        raw=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],env=ENV)
        firmware.append({"path":path,"commit":commit,"blob":oid,"sha256":digest(raw),"scope":scope,
                         "payload":parse_json(raw),"target_status":"UNVERIFIED","address_to_pin_approved":False,"runtime_import_approved":False})
    idx={k:{t:sorted(set(v)) for t,v in x.items()} for k,x in sorted(index.items())}
    return {"schema_version":1,"scope":"Source-scoped documentary lookup only; lexical mentions are not evidence of conductivity; no graph traversal or profile join.",
            "baseline_source_sha256":None,"sources":source,"component_records":entities,
            "identifier_index":idx,"terminal_index":dict(sorted(terms.items())),"drawn_edges":edges,
            "cross_references":xrefs,"firmware_references":firmware,
            "record_lookup":{k:{"source_id":v["source_id"],"pointer":v["pointer"],"kind":v["kind"]} for k,v in records.items()},
            "safety":baseline["safety"],"summary":{"identifiers":len(idx),"component_records":len(entities),
             "terminal_labels":len(terms),"terminal_occurrences":sum(map(len,terms.values())),"drawn_edges":len(edges),
             "cross_references":len(xrefs),"firmware_references":len(firmware),"approved_electrical_edges":0}}
def lookup(data,kind,value):
    if kind=="component":
        if not strict_id(value):raise ValueError("exact printed component identifier required")
        return data["identifier_index"].get(value,{"identity":[],"mention":[],"terminal":[]})
    if kind=="terminal":
        if not endpoint(value):raise ValueError("exact printed endpoint required")
        return data["terminal_index"].get(value,[])
    if kind=="page":
        return [r for r in data["cross_references"] if r["from_page"]==int(value) or r["to_page"]==int(value)]
    if kind=="firmware":
        return [r for r in data["firmware_references"] if value.casefold() in (r["path"]+" "+r["scope"]).casefold()]
    raise ValueError("unknown query")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build")
    for n in ("repo","baseline","output"):b.add_argument("--"+n,type=Path,required=True)
    q=sub.add_parser("lookup");q.add_argument("--index",type=Path,required=True)
    q.add_argument("kind",choices=["component","terminal","page","firmware"]);q.add_argument("value")
    a=p.parse_args()
    if a.command=="build":
        raw=a.baseline.read_bytes()
        baseline=parse_json(raw)
        data=build(a.repo,baseline);data["baseline_source_sha256"]=digest(raw)
        if a.output.resolve()==a.baseline.resolve():p.error("output cannot overwrite baseline")
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(canonical(data)+"\n")
        print(canonical(data["summary"]))
    else:
        data=json.loads(a.index.read_text())
        result=lookup(data,a.kind,a.value)
        print(json.dumps(result,ensure_ascii=True,indent=2))
if __name__=="__main__":main()
