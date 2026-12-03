"""Read-only regression triage: verify source content and historical review links, never change the ledger."""
import collections,hashlib,importlib.util,json,pathlib,subprocess
R=pathlib.Path("research/tp3904202"); G=R/"review_gate.py"; L=R/"deferred_review.json"
def git(*args): return subprocess.check_output(["git",*args],text=True).strip()
def read(p): return json.loads(p.read_text())
def at(commit,path):
    return json.loads(git("show",commit+":"+str(path)))
assert git("hash-object",str(G))=="bd6662a6b9981314161321bb96382b3c562e2af2"
spec=importlib.util.spec_from_file_location("gate",G); gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
ledger=read(L); entries={e["id"]:e for e in ledger["entries"]}
# Only review bookkeeping is removed for the equivalence test. Everything else,
# including source observations, cross-references and unresolved items, is compared.
ADMIN={"record_id","status","deferred_reaudit","deferred_reaudit_prior_summary"}
def evidence(p): return {k:v for k,v in p.items() if k not in ADMIN}
def fingerprint(p): return hashlib.sha256(json.dumps(evidence(p),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def source_only(p):
    return gate.source_fields({k:v for k,v in p.items() if k not in ADMIN})
def history(path,needed):
    snapshots={}
    ambiguous=set()
    for c in git("log","--format=%H","--",str(path)).splitlines():
        try: p=at(c,path)
        except subprocess.CalledProcessError: continue
        rev=p.get("record_id")
        if rev not in needed: continue
        f=fingerprint(p)
        if rev not in snapshots: snapshots[rev]=(c,f)
        elif snapshots[rev][1]!=f: ambiguous.add(rev)
    return snapshots,ambiguous
origin_cache={}
def origin_check(e,r):
    if r["outcome"]=="NO_NEW_EVIDENCE":return True
    sha=r.get("origin_review_commit")
    if not sha:return False
    key=(sha,e["origin_page"])
    if key not in origin_cache:
        try: origin_cache[key]=at(sha,R/"pages"/f"p{e['origin_page']:03d}.json")
        except (subprocess.CalledProcessError,ValueError): origin_cache[key]={}
    p=origin_cache[key]
    a=p.get("deferred_reaudit",[])
    return isinstance(a,list) and any(x.get("id")==e["id"] and x.get("source_page")==r.get("source_page") and x.get("source_revision")==r.get("source_revision") and x.get("outcome")==r.get("outcome") and x.get("finding")==r.get("rationale") and x.get("evidence_locator")==r.get("evidence_locator") for x in a)
report=[]; totals=collections.Counter()
for path in sorted((R/"pages").glob("p[0-9][0-9][0-9].json")):
    p=read(path); n=p["document"]["printed_page"]
    if n>113:continue
    due=gate.queue(ledger,p,n)
    if not due:continue
    candidates=[(d,entries[d["id"]]) for d in due]
    needed={p["record_id"]}|{r["source_revision"] for d,e in candidates for r in e["reviews"] if r.get("source_page")==n}
    hist,ambig=history(path,needed)
    fp=fingerprint(p); raw=source_only(p)
    for d,e in candidates:
        prior=[]; chosen=None
        for r in reversed(e["reviews"]):
            if r.get("source_page")!=n:continue
            rev=r.get("source_revision")
            if not gate.reviewed(e,n,rev):continue
            prior.append(rev)
            if rev not in hist or rev in ambig or p["record_id"] in ambig or hist[rev][1]!=fp:continue
            if not origin_check(e,r):continue
            chosen=r;break
        raw_terms=[t for t in e["watch_terms"] if gate.matches(t,raw)]
        scheduled=n in e["trigger_pages"]
        if chosen: kind="SOURCE_EQUIVALENT_PRIOR_REVIEW_LINK_VERIFIED"
        elif not raw_terms and not scheduled: kind="BOOKKEEPING_ONLY_MATCH_REQUIRES_DISPOSITION"
        elif prior: kind="PRIOR_REVIEW_NOT_PROVEN_EQUIVALENT"
        else: kind="NEW_SUBSTANTIVE_OR_SCHEDULED_CANDIDATE"
        x=dict(page=n,id=e["id"],revision=p["record_id"],kind=kind,issue=e["issue"],status=e["status"],reasons=d["reasons"],raw_matches=raw_terms,scheduled=scheduled,source_fingerprint=fp)
        if chosen:x.update(prior_review=chosen,prior_source_commit=hist[chosen["source_revision"]][0])
        else:x["prior_revisions"]=prior
        report.append(x);totals[kind]+=1
    print("REGRESSION_CLASSIFICATION_PAGE",n,len(due),dict(collections.Counter(x["kind"] for x in report if x["page"]==n)),flush=True)
out=R/"staging/p113_regression_classification.json"
out.write_text(json.dumps(dict(kind="READ_ONLY_CLASSIFICATION_NO_GATE_APPROVAL",checkout=git("rev-parse","HEAD"),gate_blob=git("hash-object",str(G)),ledger_blob=git("hash-object",str(L)),counts=dict(totals),items=report),ensure_ascii=False,indent=2)+"\n")
print("REGRESSION_CLASSIFICATION_TOTAL",dict(totals),flush=True)
print("RECENT_NON_EQUIVALENT",[(x["page"],x["id"],x["kind"]) for x in report if x["page"]>=107 and x["kind"]!="SOURCE_EQUIVALENT_PRIOR_REVIEW_LINK_VERIFIED"],flush=True)
