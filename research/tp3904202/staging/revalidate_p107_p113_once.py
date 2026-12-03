"""Revalidate recent revised sources against exact historical evidence and unchanged original gate.
No physical or installed topology approval. Earlier global regression remains explicitly tracked.
"""
import collections,copy,hashlib,importlib.util,json,os,pathlib,re,subprocess,sys
R=pathlib.Path("research/tp3904202");G=R/"review_gate.py";L=R/"deferred_review.json"
C=R/"staging/p113_regression_classification.json"
def git(*args):return subprocess.check_output(["git",*args],text=True).strip()
def run(*args):subprocess.run(args,check=True)
def read(p):return json.loads(p.read_text())
def write(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+"\n")
def at(c,p):return json.loads(git("show",c+":"+str(p)))
def path(n):return R/"pages"/f"p{n:03d}.json"
def commit(msg,paths):
    run("git","add",*map(str,paths));run("git","commit","-m",msg);return git("rev-parse","HEAD")
ADMIN={"record_id","status","deferred_reaudit","deferred_reaudit_prior_summary"}
def evidence(p):return {k:v for k,v in p.items() if k not in ADMIN}
def fingerprint(p):return hashlib.sha256(json.dumps(evidence(p),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def core(e):return {k:v for k,v in e.items() if k not in {"reviews","status"}}
def origin_verified(e,r):
    if r["outcome"]=="NO_NEW_EVIDENCE":return
    p=at(r["origin_review_commit"],path(e["origin_page"]))
    assert any(x.get("id")==e["id"] and x.get("source_page")==r["source_page"] and x.get("source_revision")==r["source_revision"] and x.get("outcome")==r["outcome"] and x.get("finding")==r["rationale"] and x.get("evidence_locator")==r["evidence_locator"] for x in p["deferred_reaudit"]),e["id"]
def gatecheck(n):
    p=subprocess.run([sys.executable,str(G),str(n),"--check"],text=True,capture_output=True)
    assert p.returncode==0,(n,p.returncode,p.stderr,p.stdout)
    assert not json.loads(p.stdout)["pending_reviews"]
    print("LATEST_REVISION_GATE",n,read(path(n))["record_id"],git("rev-parse","HEAD"),"exit",p.returncode,"pending 0",flush=True)
def preserve(a,b):
    assert a.keys()==b.keys()
    assert {k:v for k,v in a.items() if k!="entries"}=={k:v for k,v in b.items() if k!="entries"}
    assert len(a["entries"])==len(b["entries"])
    for x,y in zip(a["entries"],b["entries"]):
        assert {k:v for k,v in x.items() if k!="reviews"}=={k:v for k,v in y.items() if k!="reviews"},x["id"]
        assert y["reviews"][:len(x["reviews"])]==x["reviews"],x["id"]
assert git("hash-object",str(G))=="bd6662a6b9981314161321bb96382b3c562e2af2"
run(sys.executable,str(G),"--self-test")
spec=importlib.util.spec_from_file_location("gate",G);gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
classification=read(C);ledger=read(L);initial=copy.deepcopy(ledger)
assert git("hash-object",str(L))==classification["ledger_blob"]
assert len(ledger["entries"])==298 and sum(len(e["reviews"]) for e in ledger["entries"])==5113
prior_commits={107:"38b0a20bc71d8c389295f624347bd1dfc5aa3cc4",108:"a72e96abb2d82af6681de39e4d44cdb42afc788b",109:"9f64230a81ed47ab394568ffc66944f7c8df88bd",110:"5b2fe753b708e2e4468410b090df8670c932d585",111:"a62cd4bcaabc6e1fd383ea201444a976c84cc04c",112:"aeb88e8359bd6df633a87160bac65c1ed30dd4f5"}
manual={
 (107,"P030-D04"):("NO_NEW_EVIDENCE","p107 physical brake-monitor and C1 selected brake leads; later p108/p109 re-audit comments","The raw p107 physical diagram identifies brake lamp monitor and C1 leads, not cruise stalk 3/4 or 6/24 actuator. A later review annotation contains the matching 3/4 expression in the brake connector context; that is neither a component identity nor new original stalk evidence."),
 (108,"P021-D02"):("NO_NEW_EVIDENCE","p108 original 7/75 brake-monitor and 31/10,31/13 returns; later p110 review annotation","31/9 is introduced by the later p110 buckle-return review, not the original p108 brake-monitor circuit. No seat-heating, power-seat or parking-brake conductor added by p108."),
 (109,"P021-D02"):("NO_NEW_EVIDENCE","p109 panels D,J; p110 later review annotation","The raw physical page depicts 31/10 and 31/31; its later p110 annotation discusses distinct buckle 31/9. That separate evidence is already reviewed at p110, not a new p109 seat-ground conductor or shared impedance."),
 (111,"P007-D04"):("NO_NEW_EVIDENCE","p111 P111-B,E,K; later p112/p113 annotations","p111 depicts 2/36 and associated physical components without an independent market heading. Korea and 2/5 appear in later p112/p113 comparison annotations. The general physical profile is already captured; no new Korean installed market evidence from p111."),
 (112,"P001-D02"):("PARTIAL_EVIDENCE","p112 printed title and 2/5 schematic; source_conditions,market_profile","The original p112 title explicitly names USA, Canada, Korea for the seat belt and ignition key warning circuit, and shows 2/5. This is genuine market-specific document evidence despite the old candidate detector not matching the broad market/equipment watch terms in the raw fields. It supports a Korean candidate profile, not actual fitted hardware, headlamp architecture or universal wiring.")}
run("git","config","user.name","github-actions[bot]");run("git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
report=[];manual_seen=set()
for n in range(112,106,-1):
    p=read(path(n));rev=p["record_id"];fp=fingerprint(p)
    oldcommit=prior_commits[n];oldp=at(oldcommit,path(n));oldl=at(oldcommit,L)
    assert fingerprint(oldp)==fp,(n,"raw source changed")
    assert gate.queue(oldl,oldp,n)==[],(n,"historical gate not clean")
    assert git("hash-object",str(G))==git("rev-parse",oldcommit+":"+str(G)),(n,"historical gate changed")
    oldentries={e["id"]:e for e in oldl["entries"]};entries={e["id"]:e for e in ledger["entries"]}
    cls={x["id"]:x for x in classification["items"] if x["page"]==n}
    due=gate.queue(ledger,p,n);ids={d["id"] for d in due}
    assert ids==set(cls),(n,"queue changed beyond classified items",sorted(ids-set(cls)),sorted(set(cls)-ids))
    reviews=[];groups={}
    for d in due:
        e=entries[d["id"]];x=cls[d["id"]];assert x["source_fingerprint"]==fp
        if x["kind"]=="SOURCE_EQUIVALENT_PRIOR_REVIEW_LINK_VERIFIED":
            old=x["prior_review"];assert old["source_revision"]==oldp["record_id"],(n,e["id"],old["source_revision"],oldp["record_id"])
            assert old in oldentries[e["id"]]["reviews"] and old in e["reviews"],(n,e["id"],"prior review missing")
            assert core(oldentries[e["id"]])==core(e),(n,e["id"],"issue or requirements changed")
            assert gate.reviewed(oldentries[e["id"]],n,oldp["record_id"])
            origin_verified(e,old)
            r={k:old[k] for k in ("source_page","outcome","rationale","evidence_locator")}
            if "physical_evidence_id" in old:r["physical_evidence_id"]=old["physical_evidence_id"]
            r["source_revision"]=rev
            r["revalidation"]={"method":"IDENTICAL_SUBSTANTIVE_SOURCE_AND_UNCHANGED_ISSUE_REQUIREMENTS","prior_source_revision":oldp["record_id"],"prior_source_gate_commit":oldcommit,"prior_source_blob":git("rev-parse",oldcommit+":"+str(path(n))),"source_fingerprint":fp,"prior_origin_review_commit":old.get("origin_review_commit"),"prior_status":oldentries[e["id"]]["status"],"retained_current_status":e["status"]}
        else:
            assert (n,e["id"]) in manual and x["kind"]=="BOOKKEEPING_ONLY_MATCH_REQUIRES_DISPOSITION",(n,e["id"],"unreviewed regression")
            o,loc,reason=manual[n,e["id"]];manual_seen.add((n,e["id"]))
            r={"source_page":n,"source_revision":rev,"outcome":o,"rationale":reason,"evidence_locator":loc,"revalidation":{"method":"INDIVIDUAL_ORIGINAL_SOURCE_AND_LATER_ANNOTATION_DISPOSITION","source_fingerprint":fp,"matched_gate_reasons":d["reasons"]}}
        assert r["outcome"] in gate.OUTCOMES
        reviews.append((e,r))
        if r["outcome"]!="NO_NEW_EVIDENCE":groups.setdefault(e["origin_page"],[]).append((e,r))
    changed=[]
    for k,rs in sorted(groups.items()):
        pp=path(k);j=read(pp);oldj=copy.deepcopy(j)
        j["record_id"]=re.sub(r"-R(\d+)$",lambda m:"-R"+str(int(m[1])+1),j["record_id"])
        if not isinstance(j.get("deferred_reaudit"),list):
            if "deferred_reaudit" in j:
                assert "deferred_reaudit_prior_summary" not in j,(k,"summary collision")
                j["deferred_reaudit_prior_summary"]=j["deferred_reaudit"]
            j["deferred_reaudit"]=[]
        for e,r in rs:
            assert not any(a["id"]==e["id"] and a["source_revision"]==rev for a in j["deferred_reaudit"])
            j["deferred_reaudit"].append({"id":e["id"],"source_page":n,"source_revision":rev,"outcome":r["outcome"],"finding":r["rationale"],"evidence_locator":r["evidence_locator"]})
        if k>=107:
            j["status"]["page_audit_complete"]=False
            j["status"]["audit_limit"]="Later evidence/revalidation updates require current-revision gate; earlier proof preserved. No physical or installed topology approval."
        assert evidence(j)==evidence(oldj) and j["runtime_changes"] is False and j["vehicle_connection_approved"] is False
        write(pp,j);changed.append(pp)
    origin=commit(f"Record verified p{n} revision-equivalent evidence links on {len(changed)} origin records",changed) if changed else None
    prev=copy.deepcopy(ledger)
    for e,r in reviews:
        assert not gate.reviewed(e,n,rev)
        if r["outcome"]!="NO_NEW_EVIDENCE":
            r["origin_review_commit"]=origin;origin_verified(e,r)
        e["reviews"].append(r)
    preserve(prev,ledger);preserve(initial,ledger)
    write(L,ledger);lc=commit(f"Append {len(reviews)} p{n} current-revision regression dispositions with exact provenance",[L])
    gatecheck(n)
    j=read(path(n));assert j["record_id"]==rev and fingerprint(j)==fp
    j["status"]["page_audit_complete"]=True
    j["status"]["page_capture_closed"]=True
    j["status"]["audit_limit"]="Original source and current revision regression gates passed; no physical/electrical, independent exhaustive coverage or installed topology approval. Earlier global regression tracked separately."
    if "current_revision_pending" in j["status"]:j["status"]["current_revision_pending"]=0
    proof={"source_revision":rev,"checkout_commit":lc,"ledger_blob":git("hash-object",str(L)),"gate_blob":git("hash-object",str(G)),"workflow_run_id":int(os.environ["GITHUB_RUN_ID"]),"pending_reviews":0,"prior_source_gate_commit":oldcommit,"source_fingerprint":fp,"reviewed":len(reviews),"origin_review_commit":origin,"counts":dict(collections.Counter(r["outcome"] for e,r in reviews))}
    j["status"]["final_revision_gate"]=proof
    write(path(n),j);pc=commit(f"Record p{n} latest revision gate pass",[path(n)]);gatecheck(n)
    report.append(dict(page=n,proof=proof,page_commit=pc))
assert manual_seen==set(manual)
preserve(initial,ledger)
for n in range(107,114):gatecheck(n)
queue={}
for pp in sorted((R/"pages").glob("p[0-9][0-9][0-9].json")):
    p=read(pp);n=p["document"]["printed_page"]
    if n>113:continue
    due=gate.queue(ledger,p,n)
    if due:queue[str(n)]={"revision":p["record_id"],"pending":len(due),"ids":[x["id"] for x in due]}
assert not any(int(n)>=107 for n in queue)
out=R/"staging/p113_current_revision_gate_report.json"
write(out,{"kind":"RECENT_BATCH_CURRENT_REVISION_GATES_PASS_EARLIER_GLOBAL_QUEUE_RETAINED","source_and_origin_evidence":report,"all_recent_pages":[107,108,109,110,111,112,113],"ledger_entries":len(ledger["entries"]),"ledger_reviews":sum(len(e["reviews"]) for e in ledger["entries"]),"remaining_earlier_queue":queue,"remaining_earlier_total":sum(x["pending"] for x in queue.values()),"runtime_changes":False,"vehicle_connection_approved":False})
final=commit("Preserve p107–113 latest revision zero-pending gates and explicit earlier regression backlog",[out])
print("RECENT_BATCH_FINAL",final,"ALL_107_113_ZERO",True,"EARLIER_PENDING",sum(x["pending"] for x in queue.values()),"LEDGER_REVIEWS",sum(len(e["reviews"]) for e in ledger["entries"]),flush=True)
