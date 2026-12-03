"""One-time integration audit, no runtime code or gate modifications."""
import copy, json, pathlib, re, subprocess, sys, importlib.util
R=pathlib.Path("research/tp3904202")
L=R/"deferred_review.json"
PLAN=R/"staging/p111_p113_reaudit_dispositions.json"
G=R/"review_gate.py"
def git(*args): return subprocess.check_output(["git",*args],text=True).strip()
def run(*args): subprocess.run(args,check=True)
def read(p): return json.loads(p.read_text())
def write(p,j): p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+"\n")
def pagepath(n): return R/"pages"/f"p{n:03d}.json"
def commit(msg,*paths):
    run("git","add",*map(str,paths))
    run("git","commit","-m",msg)
    return git("rev-parse","HEAD")
def verify_append(old,new):
    assert old.keys()==new.keys()
    assert {k:v for k,v in old.items() if k!="entries"}=={k:v for k,v in new.items() if k!="entries"}
    assert len(new["entries"])>=len(old["entries"])
    for a,b in zip(old["entries"],new["entries"]):
        assert {k:v for k,v in a.items() if k!="reviews"}=={k:v for k,v in b.items() if k!="reviews"},a["id"]
        assert b["reviews"][:len(a["reviews"])]==a["reviews"],a["id"]
    assert len({e["id"] for e in new["entries"]})==len(new["entries"])
def check_origin(r):
    if r["outcome"]=="NO_NEW_EVIDENCE": return
    p=json.loads(git("show",r["origin_review_commit"]+":"+str(pagepath(r["origin_page"]))))
    assert any(x["id"]==r["id"] and x["source_page"]==r["source_page"] and x["source_revision"]==r["source_revision"] and x["outcome"]==r["outcome"] and x["finding"]==r["rationale"] and x["evidence_locator"]==r["evidence_locator"] for x in p["deferred_reaudit"]),r["id"]
def gate(n,expect=0):
    p=subprocess.run([sys.executable,str(G),str(n),"--check"],text=True,capture_output=True)
    assert p.returncode==expect,(n,p.returncode,p.stderr,p.stdout)
    j=json.loads(p.stdout); print("ORIGINAL_GATE",n,git("rev-parse","HEAD"),"exit",p.returncode,"pending",len(j["pending_reviews"]),flush=True)
    return j
assert git("hash-object",str(G))=="bd6662a6b9981314161321bb96382b3c562e2af2"
run(sys.executable,str(G),"--self-test")
spec=importlib.util.spec_from_file_location("gate",G); gate_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate_module)
plan=read(PLAN); ledger=read(L); oldbase=copy.deepcopy(ledger)
assert git("hash-object",str(L))==plan["base_ledger_blob"]
assert len(ledger["entries"])==plan["base_entries"]
assert sum(len(e["reviews"]) for e in ledger["entries"])==plan["base_reviews"]
run("git","config","user.name","github-actions[bot]")
run("git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
report=[]
for task in plan["pages"]:
    n=task["page"]; pp=pagepath(n); p=read(pp)
    assert git("hash-object",str(pp))==task["source_blob"],(n,"source blob changed")
    assert p["record_id"]==task["record_id"] and p["document"]["pdf_sha256"]==plan["source_pdf_sha256"]
    pending=gate_module.queue(ledger,p,n)
    ids={x["id"] for x in pending}
    assert len(ids)==len(task["reviews"]) and ids=={x["id"] for x in task["reviews"]},(n,"queue mismatch",sorted(ids-{x["id"] for x in task["reviews"]}),sorted({x["id"] for x in task["reviews"]}-ids))
    changes={}
    for r in task["reviews"]:
        if r["outcome"]!="NO_NEW_EVIDENCE": changes.setdefault(r["origin_page"],[]).append(r)
    changed=[]
    for k,rs in changes.items():
        path=pagepath(k); original=read(path); j=copy.deepcopy(original)
        j["record_id"]=re.sub(r"-R(\d+)$",lambda m:"-R"+str(int(m[1])+1),j["record_id"])
        if not isinstance(j.get("deferred_reaudit"),list):
            if "deferred_reaudit" in j:
                assert "deferred_reaudit_prior_summary" not in j,(k,"summary collision")
                j["deferred_reaudit_prior_summary"]=j["deferred_reaudit"]
            j["deferred_reaudit"]=[]
        for r in rs:
            assert not any(x["id"]==r["id"] and x["source_revision"]==r["source_revision"] for x in j["deferred_reaudit"])
            j["deferred_reaudit"].append(dict(id=r["id"],source_page=n,source_revision=r["source_revision"],outcome=r["outcome"],finding=r["rationale"],evidence_locator=r["evidence_locator"]))
        # Keep old page-gate proof; revised records are not certified by the old proof.
        if k>=107:
            j["status"]["page_audit_complete"]=False
            j["status"]["audit_limit"]="Prior source gate proof preserved; later source evidence updated this revision. Current-revision regression review not yet cleared. No physical or topology approval."
        ignored={"record_id","deferred_reaudit","deferred_reaudit_prior_summary","status"}
        assert {k:v for k,v in original.items() if k not in ignored}=={k:v for k,v in j.items() if k not in ignored}
        assert j["runtime_changes"] is False and j["vehicle_connection_approved"] is False
        write(path,j); changed.append(path)
    origin=commit(f"Reaudit {len(changed)} origin records against p{n} original evidence",*changed)
    prev=copy.deepcopy(ledger); by={x["id"]:x for x in ledger["entries"]}
    for r in task["reviews"]:
        e=by[r["id"]]; assert e["origin_page"]==r["origin_page"] and e["status"]==r["prior_status"]
        assert not any(x["source_revision"]==r["source_revision"] for x in e["reviews"])
        v={k:r[k] for k in ("source_page","source_revision","outcome","rationale","evidence_locator")}
        if r["outcome"]!="NO_NEW_EVIDENCE":
            v["origin_review_commit"]=origin
            check_origin(dict(v,id=r["id"],origin_page=r["origin_page"]))
        e["reviews"].append(v)
    for e in task["new_entries"]:
        assert e["id"] not in by and e["origin_page"]==n and not e["reviews"]
        ledger["entries"].append(e)
    verify_append(prev,ledger);verify_append(oldbase,ledger)
    write(L,ledger); lc=commit(f"Append {len(task['reviews'])} p{n} individual reviews and {len(task['new_entries'])} deferred items",L)
    gate(n)
    proof=dict(source_revision=p["record_id"],checkout_commit=lc,ledger_blob=git("hash-object",str(L)),gate_blob=git("hash-object",str(G)),pending_reviews=0,workflow_run_id=int(__import__("os").environ["GITHUB_RUN_ID"]),review_counts=task["counts"],new_items=len(task["new_entries"]),origin_review_commit=origin)
    p["status"]["page_audit_complete"]=True;p["status"]["page_capture_closed"]=True
    p["status"]["audit_limit"]="Original source-page gate passed on exact snapshot; independent exhaustive coverage, actual fitment, physical/electrical validation and installed topology remain unapproved."
    p["status"]["final_source_gate"]=proof
    assert p["status"]["topology_approved"] is False and p["runtime_changes"] is False and p["vehicle_connection_approved"] is False
    write(pp,p);pc=commit(f"Record p{n} exact source gate evidence without physical approval",pp);gate(n)
    report.append(dict(page=n,origin=origin,ledger_commit=lc,page_commit=pc,proof=proof))
    print("SOURCE_AUDIT_COMPLETE",n,"origin",origin,"ledger",lc,"page",pc,flush=True)
assert len(ledger["entries"])==298 and sum(len(e["reviews"]) for e in ledger["entries"])==5113
verify_append(oldbase,ledger)
queue={}
for pp in sorted((R/"pages").glob("p[0-9][0-9][0-9].json")):
    p=read(pp);n=p["document"]["printed_page"]
    if n>113: continue
    due=gate_module.queue(ledger,p,n)
    if due: queue[str(n)]=dict(revision=p["record_id"],pending=len(due),ids=[x["id"] for x in due])
# Do not turn historical gate invalidation into a pass.
assert "113" not in queue
out=R/"staging/p111_p113_integration_execution.json"
write(out,dict(kind="SOURCE_GATES_EXECUTED_REGRESSION_OPEN_IF_NONZERO",base=plan["base_commit"],original_gate=git("hash-object",str(G)),source_audits=report,ledger_entries=len(ledger["entries"]),ledger_reviews=sum(len(e["reviews"]) for e in ledger["entries"]),regression_queue=queue,regression_total=sum(x["pending"] for x in queue.values()),runtime_changes=False,vehicle_connection_approved=False))
final=commit("Preserve exact integration gate evidence and unresolved cumulative regression queue",out)
print("INTEGRATED_FINAL",final,"REGRESSION_PAGES",len(queue),"REGRESSION_TOTAL",sum(x["pending"] for x in queue.values()),flush=True)
print("RECENT_REGRESSION",{k:v["pending"] for k,v in queue.items() if int(k)>=107},flush=True)
assert git("hash-object",str(G))=="bd6662a6b9981314161321bb96382b3c562e2af2"
