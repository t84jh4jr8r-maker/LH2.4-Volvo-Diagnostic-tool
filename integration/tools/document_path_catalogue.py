#!/usr/bin/env python3
"""I07: lossless document path catalogue and source-linked related-record lookup.
No inferred continuity, transitive electrical graph, pin aliasing or live I/O.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from build_reference_baseline import digest, ptr
from triage_variants import canonical, parse_json
from typed_document_lookup import endpoint, strict_id, mentions

# Local labels are opaque; scope is always the exact source page. A bare
# component is not a pin, and a junction name never joins other pages.
LOCAL=re.compile(r"^(?:J_[A-Za-z0-9_]+|UNNUMBERED_[A-Za-z0-9_]+)$")
QUALIFIED=re.compile(r"^([0-9]+/[0-9]+|[CD][0-9]+):([A-Za-z0-9_+/-]+(?::[A-Za-z0-9_+/-]+)*)$")
# Explicit document-local names observed in the pinned p28 and p40 records.
# These are labels for internal schematic features, not physical pin assignments.
PAGE_LOCAL_LABELS={
    28:{"FAN_FUSE:in","FAN_FUSE:out","K_LOW:COM","K_HIGH:COM",
        "COIL_HIGH:+","COIL_HIGH:-","K_HIGH:NC","COIL_LOW:+",
        "COIL_LOW:-","K_LOW:NO","K_HIGH:NO"},
    40:{"D_CHARGE:anode","D_CHARGE:cathode"},
}
def locator(v,page=None):
    if not isinstance(v,str):return None
    e=endpoint(v)
    if e:return {"kind":"EXPLICIT_TERMINAL_LABEL","raw":v,"component":e["component"],"parsed":e}
    m=QUALIFIED.fullmatch(v)
    if m:return {"kind":"QUALIFIED_DOCUMENT_LABEL","raw":v,"component":m[1],"parsed":None}
    if strict_id(v):return {"kind":"COMPONENT_WITHOUT_TERMINAL","raw":v,"component":v,"parsed":None}
    if LOCAL.fullmatch(v) or v in PAGE_LOCAL_LABELS.get(page,set()):return {"kind":"PAGE_LOCAL_LABEL","raw":v,"component":None,"parsed":None}
    return None

def classify(v,page=None):
    if isinstance(v,dict) and isinstance(v.get("a"),str) and isinstance(v.get("b"),str):
        a,b=locator(v["a"],page),locator(v["b"],page)
        return ("ENDPOINT_PAIR" if a and b else "OPAQUE_ENDPOINT_PAIR",a,b)
    if isinstance(v,list) and len(v)==3 and isinstance(v[0],str) and isinstance(v[2],str):
        a,b=locator(v[0],page),locator(v[2],page)
        return ("ENDPOINT_PAIR" if a and b else "OPAQUE_ENDPOINT_PAIR",a,b)
    if isinstance(v,list):
        return ("ORDERED_SOURCE_TOKENS",None,None)
    return ("RAW_SOURCE_RECORD",None,None)

def build(baseline,typed):
    if any(baseline["safety"].values()) or any(typed["safety"].values()):raise ValueError("unsafe input")
    sources=baseline["sources"]
    pages={x["source_id"]:x["printed_page"] for x in baseline["pages"]}
    records={r["id"]:r for r in baseline["records"]}
    if len(records)!=len(baseline["records"]):raise ValueError("duplicate record")
    if set(records)!=set(typed["record_lookup"]):raise ValueError("typed coverage mismatch")
    paths=[];obd=[];panels=[];traces=[]
    def ref(r):
        return {"record_id":r["id"],"source_id":r["source_id"],"pointer":r["pointer"],
                "page":pages.get(r["source_id"])}
    def entry(r,kind,payload,suffix=""):
        q=ref(r)
        if suffix:q["pointer"]+=suffix
        return dict(q,kind=kind,payload=payload,target_status="UNVERIFIED",
                    runtime_import_approved=False,conductivity_inferred=False)
    for r in records.values():
        v=r["payload"]; k=r["kind"]; p=r["pointer"]; page=pages.get(r["source_id"])
        if k=="drawn_edge_observation":
            kind,a,b=classify(v,page)
            paths.append(dict(entry(r,kind,v),a=a,b=b,
                         scope_key=digest(canonical([r["source_id"],r["pointer"]]).encode()),
                         electrical_edge_approved=False))
        if k in ("circuit_observation","connection_observation","signal_observation") or (
             page is not None and re.fullmatch(r"/(?:paths|functional_groups)(?:/[0-9]+)?",p)):
            traces.append(entry(r,"DOCUMENT_TRACE_RECORD",v))
        # Explicit printed OBD A/B map only; no line drawn != physical vacancy.
        if page==98 and p=="/socket_map":
            for block in ("A","B"):
                for n,val in sorted(v[block].items()):
                    if not re.fullmatch(r"[1-8]",n):raise ValueError("unexpected socket")
                    obd.append(dict(entry(r,"OBD_SOCKET_OBSERVATION",val,ptr(block,n)),
                              label="17/11:"+block+n,physical_orientation_verified=False,
                              physical_vacancy_inferred=False,active_command_approved=False))
        # Cluster legend and nested printed pin rows. Keep the original panel key
        # (5/1A != independently established alias of 5/1:A).
        if page==114 and p=="/connector_legend":
            for name,group in sorted(v.items()):
                for n,val in sorted(group.get("pins",{}).items()):
                    panels.append(dict(entry(r,"PANEL_PIN_OBSERVATION",val,ptr(name,"pins",n)),
                                  panel_raw=name,pin_raw=n,physical_alias_approved=False))
        # Preserve all terminal-label maps, including nonnumeric/ambiguous labels.
        if p=="/terminal_labels" and isinstance(v,dict):
            for name,val in sorted(v.items()):
                panels.append(dict(entry(r,"TERMINAL_LABEL_GROUP",val,ptr(name)),
                              panel_raw=name,pin_raw=None,physical_alias_approved=False))
    assert len(paths)==90
    assert len({p["record_id"] for p in paths})==90
    assert len(obd)==16
    # All path observations have a source; no silent omission or implied pair.
    counts=Counter(x["kind"] for x in paths)
    return {"schema_version":1,"scope":"Document relationships only; pair labels and ordered source tokens are not a verified conductive graph.",
            "sources":sources,"path_records":paths,"trace_records":traces,"obd_sockets":obd,"panel_records":panels,
            "summary":{"drawn_edge_source_records":len(paths),"path_classes":dict(sorted(counts.items())),
                       "trace_records":len(traces),"obd_sockets":len(obd),"panel_records":len(panels),
                       "approved_electrical_edges":0},"safety":baseline["safety"]}

def printed_range_matches(payload,identifier):
    # Only the explicitly printed fuse group; no generic alias expansion.
    if not isinstance(payload,dict) or payload.get("id")!="11/1-26":return False
    m=re.fullmatch(r"11/([1-9][0-9]?)",identifier)
    return bool(m and 1<=int(m[1])<=26)

def query(baseline,typed,catalogue,identifier):
    if not strict_id(identifier):raise ValueError("exact printed identifier required, e.g. 11/1")
    records={r["id"]:r for r in baseline["records"]}
    pages={p["source_id"]:p["printed_page"] for p in baseline["pages"]}
    rel=typed["identifier_index"].get(identifier,{"identity":[],"terminal":[],"mention":[]})
    range_ids={rid for rid,r in records.items()
               if r["kind"]=="component_identity" and printed_range_matches(r["payload"],identifier)}
    hits=[]
    for rid in sorted(set().union(*map(set,rel.values()))|range_ids):
        r=records[rid]
        hits.append({"record_id":rid,"source":baseline["sources"][r["source_id"]],
                     "pointer":r["pointer"],"page":pages.get(r["source_id"]),"kind":r["kind"],
                     "relations":[k for k,v in rel.items() if rid in v]+(["printed_range_reference"] if rid in range_ids else []),"payload":r["payload"]})
    path_hits=[x for x in catalogue["path_records"] if identifier in mentions(x["payload"])]
    trace_hits=[x for x in catalogue["trace_records"] if identifier in mentions(x["payload"])]
    return {"identifier":identifier,"scope":"Lexical and explicit documentary references, including exclusions. Not electrically reachable loads.",
            "official_names":[h for h in hits if h["kind"]=="component_identity" and "identity" in h["relations"]],
            "official_range_references":[h for h in hits if "printed_range_reference" in h["relations"]],
            "document_pages":sorted({h["page"] for h in hits if h["page"] is not None}),
            "observations":hits,"related_path_records":path_hits,"related_trace_records":trace_hits,
            "conductive_graph_available":False,"vehicle_connection_approved":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    for mode in ("build","query"):
        a=sub.add_parser(mode)
        for n in ("baseline","typed","output"):a.add_argument("--"+n,type=Path,required=True)
        if mode=="query":
            a.add_argument("--catalogue",type=Path,required=True);a.add_argument("identifier")
    a=p.parse_args()
    inputs=[a.baseline,a.typed]+([a.catalogue] if a.cmd=="query" else [])
    if a.output.resolve() in {x.resolve() for x in inputs}:p.error("output cannot overwrite sources")
    b,t=[parse_json(x.read_bytes()) for x in inputs[:2]]
    if t["baseline_source_sha256"]!=digest(a.baseline.read_bytes()):raise ValueError("baseline hash mismatch")
    if a.cmd=="build":r=build(b,t)
    else:
        c=parse_json(a.catalogue.read_bytes())
        # Refuse stale or independently altered catalogue, not just unsafe flags.
        if canonical(c)!=canonical(build(b,t)):raise ValueError("catalogue mismatch")
        r=query(b,t,c,a.identifier)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(canonical(r)+"\n")
    if a.cmd=="build":print(canonical(r["summary"]))
    else:print(canonical({"identifier":r["identifier"],"pages":r["document_pages"],
                          "hits":len(r["observations"]),"paths":len(r["related_path_records"]),
                          "traces":len(r["related_trace_records"])}))
if __name__=="__main__":main()
