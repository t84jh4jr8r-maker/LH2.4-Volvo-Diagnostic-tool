#!/usr/bin/env python3
"""Read-only evidence collector. Not an approval gate. No historical code is executed."""
import argparse, hashlib, json, pathlib, re, subprocess, tempfile
SHA = re.compile(r"[0-9a-f]{40}")
def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])
def blob_id(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
def collect(repo, head, out):
    repo, out = pathlib.Path(repo).resolve(), pathlib.Path(out).resolve()
    if not SHA.fullmatch(head) or git(repo,"rev-parse",head).decode().strip()!=head:
        raise RuntimeError("Exact source commit required")
    if git(repo,"rev-parse","--is-shallow-repository").strip()!=b"false":
        raise RuntimeError("Shallow history prohibited")
    if git(repo,"rev-parse","--show-object-format").strip()!=b"sha1":
        raise RuntimeError("Unsupported git object format")
    if out.exists() and any(out.iterdir()):
        raise RuntimeError("Refuse to overwrite evidence directory")
    out.mkdir(parents=True, exist_ok=True)
    (out/"legacy_workflows").mkdir(exist_ok=True)
    commits=git(repo,"rev-list",head).decode().splitlines()
    expected=int(git(repo,"rev-list","--count",head))
    if len(commits)!=expected or len(set(commits))!=expected or head not in commits:
        raise RuntimeError("Incomplete or duplicate commit traversal")
    inventory, occurrences, trees = {}, {}, []
    for commit in commits:
        files=[]
        for row in git(repo,"ls-tree","-rz",commit,"--",".github/workflows").split(b"\0"):
            if not row: continue
            meta,path=row.split(b"\t",1)
            mode,kind,sha=meta.decode().split()
            path=path.decode("utf-8")
            if kind!="blob" or not SHA.fullmatch(sha) or mode not in ("100644","100755"):
                raise RuntimeError(f"Unsupported workflow tree entry: {commit} {path} {mode} {kind}")
            files.append({"path":path,"blob":sha,"mode":mode})
            if sha not in inventory:
                raw=git(repo,"cat-file","blob",sha)
                if blob_id(raw)!=sha:
                    raise RuntimeError(f"Git blob mismatch {sha}")
                archive=f"legacy_workflows/{sha}.yml.txt"
                (out/archive).write_bytes(raw)
                inventory[sha]={"blob":sha,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"archive_path":archive}
                occurrences[sha]=[]
            occurrences[sha].append({"commit":commit,"path":path,"mode":mode})
        trees.append({"commit":commit,"files":files})
    for sha in inventory:
        inventory[sha]["occurrences"]=occurrences[sha]
    manifest={"schema_version":1,"status":"ARCHIVED_NOT_APPROVED","source_commit":head,
              "scope":"All reachable commits of pinned source branch, not unrelated branches or unreachable objects",
              "commits_examined":len(commits),"unique_workflow_blobs":len(inventory),
              "commits_with_workflows":sum(bool(t["files"]) for t in trees),
              "commits":trees,"blobs":sorted(inventory.values(),key=lambda x:x["blob"]),
              "approval":False,"assertion_mapping_complete":False,"regression_complete":False}
    (out/"legacy_inventory.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k not in ("commits","blobs")},indent=2))
    return manifest
def self_test():
    with tempfile.TemporaryDirectory() as td:
        r=pathlib.Path(td)/"repo"; r.mkdir()
        git(r,"init","-b","main");git(r,"config","user.email","test@example.invalid");git(r,"config","user.name","test")
        git(r,"commit","--allow-empty","-m","root")
        base=git(r,"rev-parse","HEAD").decode().strip()
        p=r/".github/workflows/check.yml";p.parent.mkdir(parents=True)
        raw1=b"name: old\n";p.write_bytes(raw1);git(r,"add",".");git(r,"commit","-m","add")
        raw2=b"name: revised\n";p.write_bytes(raw2);git(r,"add",".");git(r,"commit","-m","modify")
        git(r,"rm",str(p.relative_to(r)));git(r,"commit","-m","delete")
        git(r,"checkout","-b","side",base);p.parent.mkdir(parents=True,exist_ok=True)
        raw3=b"name: second-parent\n";p.write_bytes(raw3);git(r,"add",".");git(r,"commit","-m","side")
        git(r,"checkout","main");git(r,"merge","--no-ff","side","-m","merge")
        h=git(r,"rev-parse","HEAD").decode().strip();out=pathlib.Path(td)/"evidence"
        m=collect(r,h,out)
        if {b["blob"] for b in m["blobs"]}!={blob_id(x) for x in (raw1,raw2,raw3)}:
            raise RuntimeError("Historical versions missing")
        for b in m["blobs"]:
            raw=(out/b["archive_path"]).read_bytes()
            if blob_id(raw)!=b["blob"] or hashlib.sha256(raw).hexdigest()!=b["sha256"]:
                raise RuntimeError("Archive corruption")
        try: collect(r,h,out)
        except RuntimeError: pass
        else: raise RuntimeError("Overwrite should fail")
        try: collect(r,"main",pathlib.Path(td)/"bad")
        except RuntimeError: pass
        else: raise RuntimeError("Mutable ref should fail")
        print("Synthetic history tests passed: added, modified, deleted, merged parent, exact bytes, overwrite rejection, mutable-ref rejection")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--repo",default=".")
    p.add_argument("--head")
    p.add_argument("--out")
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        if not a.head or not a.out:p.error("--head and --out required")
        collect(a.repo,a.head,a.out)
