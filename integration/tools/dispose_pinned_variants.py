#!/usr/bin/env python3
"""I03 disposition catalogue: retain every pinned variant, isolate unresolved changes."""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
from triage_variants import canonical, parse_json, differences
from scan_pinned_objects import ENV

# Explicitly bounded projection; not an electrical validation or a source override.
PAGE_AUDIT_FIELDS = frozenset(("record_id", "status", "next", "deferred_reaudit",
    "deferred_reaudit_prior_summary", "source_locator", "unresolved_items",
    "source_conflicts", "runtime_changes", "vehicle_connection_approved"))
PAGE_REQUIRED = ("document", "record_id", "status")
SAFETY_KEYS = {"vehicle_connection_approved", "topology_approved", "runtime_changes",
               "s00_pass", "runtime_enabled", "page_audit_complete", "page_capture_closed"}

def hash_json(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()

def same(a,b):
    return canonical(a) == canonical(b)

def page_parts(obj):
    if not isinstance(obj, dict) or not all(k in obj for k in PAGE_REQUIRED):
        return None
    doc = obj["document"]
    if not isinstance(doc,dict) or not all(k in doc for k in ("id","pdf_sha256","printed_page")):
        return None
    return ({k:v for k,v in obj.items() if k not in PAGE_AUDIT_FIELDS},
            {k:v for k,v in obj.items() if k in PAGE_AUDIT_FIELDS})

def keyed_records(o):
    if not isinstance(o,dict) or not isinstance(o.get("id"),str) or not isinstance(o.get("records"),list):
        return None
    out={}
    for r in o["records"]:
        if not isinstance(r,dict) or not isinstance(r.get("id"),str) or r["id"] in out:
            return None
        out[r["id"]]=r
    return out

def code_symbols(raw):
    tree=ast.parse(raw)
    symbols={}
    rest=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            if node.name in symbols:
                return None
            symbols[node.name]=ast.dump(node,include_attributes=False)
        else:
            rest.append(ast.dump(node,include_attributes=False))
    return symbols,rest,[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]

def safety_fields(obj, prefix=()):
    out={}
    if isinstance(obj,dict):
        for k,v in obj.items():
            path=prefix+(k,)
            if k in SAFETY_KEYS:
                out["/"+"/".join(path)]=v
            out.update(safety_fields(v,path))
    elif isinstance(obj,list):
        for i,v in enumerate(obj):
            out.update(safety_fields(v,prefix+(str(i),)))
    return out

def classify_pair(path,a,b):
    if path.endswith(".json"):
        try:
            aa,bb=parse_json(a),parse_json(b)
        except (ValueError,UnicodeError,RecursionError):
            return {"kind":"JSON_PARSE_REVIEW"}
        if same(aa,bb):
            return {"kind":"JSON_STRUCTURAL_EQUAL"}
        if re.fullmatch(r"research/tp3904202/pages/p\d+\.json",path):
            pa,pb=page_parts(aa),page_parts(bb)
            if pa and pb and same(aa["document"],bb["document"]):
                changed=sorted(k for k in set(pa[1])|set(pb[1]) if k not in pa[1] or k not in pb[1] or not same(pa[1][k],pb[1][k]))
                core_changed=sorted(k for k in set(pa[0])|set(pb[0]) if k not in pa[0] or k not in pb[0] or not same(pa[0][k],pb[0][k]))
                return {"kind":"PAGE_AUDIT_FIELDS_ONLY" if not core_changed else "PAGE_CORE_VARIATION",
                        "core_fields_changed":core_changed,"audit_fields_changed":changed,
                        "left_revision":aa["record_id"],"right_revision":bb["record_id"],
                        "left_core_sha256":hash_json(pa[0]),"right_core_sha256":hash_json(pb[0]),
                        "safety_fields_equal":same(safety_fields(aa),safety_fields(bb))}
            return {"kind":"PAGE_IDENTITY_OR_SCHEMA_REVIEW"}
        ar,br=keyed_records(aa),keyed_records(bb)
        if path.startswith("specifications/") and ar is not None and br is not None and aa["id"]==bb["id"]:
            common=set(ar)&set(br)
            changed=sorted(k for k in common if not same(ar[k],br[k]))
            added=sorted(set(br)-set(ar))
            removed=sorted(set(ar)-set(br))
            meta_equal=same({k:v for k,v in aa.items() if k!="records"},{k:v for k,v in bb.items() if k!="records"})
            # A content superset is a candidate only, never an approval.
            kind=("SPEC_ADDITIVE_CANDIDATE" if not changed and meta_equal and bool(added)!=bool(removed)
                  else "SPEC_RECORD_VARIATION")
            return {"kind":kind,"changed_ids":changed,"added_ids":added,"removed_ids":removed,
                    "metadata_equal":meta_equal}
        if isinstance(aa,dict) and isinstance(bb,dict):
            return {"kind":"JSON_OTHER_VARIATION","top_keys_changed":sorted(k for k in set(aa)|set(bb)
                    if k not in aa or k not in bb or not same(aa[k],bb[k]))}
        return {"kind":"JSON_OTHER_VARIATION"}
    if path.endswith(".py"):
        try:
            sa,sb=code_symbols(a),code_symbols(b)
        except (SyntaxError,ValueError,UnicodeError):
            return {"kind":"PYTHON_PARSE_REVIEW"}
        if sa is None or sb is None:
            return {"kind":"PYTHON_DUPLICATE_SYMBOL_REVIEW"}
        aa,ar,ao=sa;bb,br,bo=sb
        return {"kind":"PYTHON_SYMBOL_VARIATION","added_symbols":sorted(set(bb)-set(aa)),
                "removed_symbols":sorted(set(aa)-set(bb)),
                "changed_symbols":sorted(k for k in set(aa)&set(bb) if aa[k]!=bb[k]),
                "module_statements_changed":ar!=br,"symbol_order_changed":ao!=bo}
    return {"kind":"OTHER_CONTENT_REVIEW"}

def domain(path):
    if path.startswith("research/tp3904202/"): return "wiring"
    if path.startswith(".github/"): return "ci"
    if path.startswith("specifications/"): return "specifications"
    if path.startswith("research/"): return "/".join(path.split("/")[:2])
    if path.startswith("research_materials/"): return "research_materials"
    if path.startswith("tests/") or "/test_" in path: return "tests"
    if path.startswith("docs/") or path.lower().endswith(".md"): return "documentation"
    if path.startswith("prototype/"): return "prototype"
    return "other"

def build(repo,inventory,triage):
    pins=inventory["branch_pins"]
    if pins!=triage["branch_pins"]:
        raise ValueError("source pin mismatch")
    base=inventory["baseline_index"]
    entries=defaultdict(lambda:defaultdict(list))
    for i,inv in enumerate(inventory["inventories"]):
        if [inv["branch"],inv["sha"]]!=pins[i]:
            raise ValueError("inventory branch mismatch")
        for path,mode,kind,oid in inv["entries"]:
            entries[path][(mode,kind,oid)].append(i)
    cache={}
    def blob(oid):
        if oid not in cache:
            raw=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],env=ENV)
            if hashlib.sha256(raw).hexdigest()!=inventory["blob_metadata"][oid]["sha256"]:
                raise ValueError("blob mismatch "+oid)
            cache[oid]=raw
        return cache[oid]
    rows=[]
    for path,variants in sorted(entries.items()):
        vv=[{"mode":m,"kind":k,"oid":o,"branches":ids,
             "sha256":inventory["blob_metadata"][o]["sha256"] if k=="blob" else None}
             for (m,k,o),ids in sorted(variants.items())]
        present={i for v in vv for i in v["branches"]}
        missing=sorted(set(range(len(pins)))-present)
        pairs=[]
        for l,r in itertools.combinations(vv,2):
            if l["kind"]!= "blob" or r["kind"]!="blob":
                d={"kind":"NON_BLOB_REVIEW"}
            elif l["mode"]!=r["mode"]:
                d={"kind":"MODE_VARIATION_REVIEW"}
            else:
                d=classify_pair(path,blob(l["oid"]),blob(r["oid"]))
            pairs.append(dict(d,left_oid=l["oid"],right_oid=r["oid"]))
        if len(vv)==1:
            disposition=("COMMON_EXACT" if not missing else "BASELINE_ASSET_RETAIN" if base in present
                         else "NON_BASELINE_ASSET_RETAIN")
        else:
            kinds={p["kind"] for p in pairs}
            if kinds=={"PAGE_AUDIT_FIELDS_ONLY"}:
                disposition="PAGE_AUDIT_VARIANTS_RETAIN"
            elif kinds=={"SPEC_ADDITIVE_CANDIDATE"}:
                disposition="SPEC_SUPERSET_CANDIDATE_RETAIN"
            else:
                disposition="MULTIPLE_VARIANTS_RETAIN_REVIEW"
        rows.append({"path":path,"domain":domain(path),"disposition":disposition,
                     "variants":vv,"absent_branches":missing,"pairs":pairs,
                     "selection":None,"runtime_import_approved":False})
    assert len(rows)==inventory["counts"]["unique_paths"]
    assert sum(len(v["branches"]) for r in rows for v in r["variants"])==inventory["counts"]["file_occurrences"]
    assert sum(len(r["variants"]) for r in rows if len(r["variants"])>1)>0
    variants=[r for r in rows if len(r["variants"])>1]
    expected={r["path"] for r in triage["path_rows"] if len(r["variants"])>1}
    assert {r["path"] for r in variants}==expected
    return {"schema_version":1,"branch_pins":pins,"baseline_index":base,
            "counts":dict(sorted(Counter(r["disposition"] for r in rows).items())),
            "pair_counts":dict(sorted(Counter(p["kind"] for r in rows for p in r["pairs"]).items())),
            "domain_counts":dict(sorted(Counter(r["domain"] for r in rows).items())),
            "rows":rows,"scope":"All pinned tip paths; all variants retained by immutable commit/path/blob references. Absence is not deletion approval. Audit-only projection does not imply source correctness; no canonical runtime selection.",
            "safety":{"vehicle_connection_approved":False,"topology_approved":False,"s00_pass":False,
                      "runtime_changes":False,"merge_approved":False},
            "engineering_adjudication_complete":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","inventory","triage","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.inventory.resolve(),a.triage.resolve()):
        p.error("output must not overwrite sources")
    result=build(a.repo,json.loads(a.inventory.read_text()),json.loads(a.triage.read_text()))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(canonical(result)+"\n",encoding="utf-8")
    print(canonical({k:result[k] for k in ("counts","pair_counts","domain_counts")}))
    for r in result["rows"]:
        if r["disposition"] in ("PAGE_AUDIT_VARIANTS_RETAIN","SPEC_SUPERSET_CANDIDATE_RETAIN"):
            print("CANDIDATE",r["path"],r["disposition"])
        if any(p["kind"]=="PAGE_CORE_VARIATION" for p in r["pairs"]):
            print("CORE_REVIEW",r["path"],sorted({k for p in r["pairs"] for k in p.get("core_fields_changed",[])}))
if __name__=="__main__":
    main()
