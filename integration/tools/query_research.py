#!/usr/bin/env python3
"""Read-only lookup of pinned research files; explicit variant selection is required."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from scan_pinned_objects import ENV

def load_registry(repo, manifest):
    rows={}
    for branch,commit in manifest["branch_pins"]:
        if not re.fullmatch(r"[0-9a-f]{40}",commit):
            raise ValueError("exact SHA required")
        actual=subprocess.check_output(["git","-C",str(repo),"rev-parse","--verify",commit+"^{commit}"],env=ENV).decode().strip()
        if actual!=commit:
            raise ValueError("commit mismatch")
        for entry in subprocess.check_output(["git","-C",str(repo),"ls-tree","-r","-z","--full-tree",commit],env=ENV).split(b"\0"):
            if not entry: continue
            header,path=entry.split(b"\t",1)
            mode,kind,oid=header.decode("ascii").split()
            path=path.decode("utf-8","surrogateescape")
            rows.setdefault(path,{}).setdefault((mode,kind,oid),[]).append({"branch":branch,"commit":commit})
    return rows

def describe(path,variants):
    return {"path":path,"variants":[{"mode":mode,"kind":kind,"oid":oid,"sources":sources}
            for (mode,kind,oid),sources in sorted(variants.items())],
            "runtime_import_approved":False,"electrical_validation_inferred":False}

def list_matches(rows,query):
    q=query.casefold()
    return [describe(path,variants) for path,variants in sorted(rows.items()) if q in path.casefold()]

def read_blob(repo,rows,path,commit):
    if path not in rows:
        raise ValueError("unknown path")
    matches=[(m,k,o) for (m,k,o),sources in rows[path].items()
             if any(s["commit"]==commit for s in sources)]
    if len(matches)!=1 or matches[0][1]!="blob":
        raise ValueError("not a unique pinned blob at requested path")
    mode,kind,oid=matches[0]
    if mode not in ("100644","100755"):
        raise ValueError("not an ordinary file")
    raw=subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],env=ENV)
    # Verify raw bytes against the Git blob identity, not decoded text.
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=oid:
        raise ValueError("blob identity mismatch")
    return raw,{"path":path,"commit":commit,"oid":oid,"sha256":hashlib.sha256(raw).hexdigest(),
                "runtime_import_approved":False,"electrical_validation_inferred":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=Path("."))
    p.add_argument("--manifest",type=Path,default=Path("integration/manifests/I01_I02_remote_snapshot.json"))
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("find");a.add_argument("query")
    a=sub.add_parser("page");a.add_argument("number",type=int)
    a=sub.add_parser("show");a.add_argument("path");a.add_argument("--commit",required=True)
    args=p.parse_args()
    rows=load_registry(args.repo,json.loads(args.manifest.read_text()))
    if args.command=="find":
        result=list_matches(rows,args.query)
    elif args.command=="page":
        if not 1<=args.number<=171: p.error("printed page must be 1..171")
        path=f"research/tp3904202/pages/p{args.number:03}.json"
        result=describe(path,rows[path]) if path in rows else {"path":path,"variants":[]}
    else:
        raw,meta=read_blob(args.repo,rows,args.path,args.commit)
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            p.error("LFS pointer only; payload not available")
        try: content=raw.decode("utf-8")
        except UnicodeError: p.error("binary blob; use Git with the reported source SHA")
        result={"provenance":meta,"content":content}
    print(json.dumps(result,ensure_ascii=True,indent=2))
if __name__=="__main__":
    main()
