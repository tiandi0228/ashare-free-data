"""Bind frozen P2 feature gaps to independently accepted P3 retrospective evidence."""
import argparse,hashlib,json,zipfile
from collections import Counter
from pathlib import Path
PIN="bee1c655e542bbff52fb3684fff4256af1303da315513327ace7ba2a01d7907d"
FROZEN="29c314f023379729e5308b805a0ecd35188eccbdaeed4046387b7a2e1d35981d"
KINDS={"RETROSPECTIVE_INTERVAL_MATCH","ANNOUNCED_RESUME_AFTER_CUTOFF","DELISTING_TAIL_RETROSPECTIVELY_EXPLAINED","PENDING_DELIST_DECISION_HALT_OBSERVED"}
def safe(r):
    if r["trade_gate"]!="BLOCKED" or r["orders"]!=[] or r["executable_candidates"]!=[] or r["historical_PIT_verified"] is not False:raise ValueError("unsafe report")
def build(agg,queue,timeline,extensions):
    for r in (agg,queue,timeline,*extensions):safe(r)
    if agg["target_asof"]!="2026-11-25" or any(r["asof"]!=agg["target_asof"] for r in (queue,timeline,*extensions)):raise ValueError("epoch mismatch")
    if queue["source_artifact_sha256"]!=FROZEN:raise ValueError("wrong source")
    rows=agg["results"];by={r["code"]:r for r in rows}
    if len(rows)!=3194 or len(by)!=3194 or agg["accepted_issuers"]!=3194 or agg["research_feature_issuers"]!=3175:raise ValueError("wrong universe")
    gaps={k:r for k,r in by.items() if r["recovered_at_new_cutoff"] is False}
    tasks={r["issuer"]:r for r in queue["tasks"]}
    if len(gaps)!=19 or len(tasks)!=19 or len(queue["tasks"])!=19 or set(gaps)!=set(tasks):raise ValueError("wrong gap scope")
    initial={r["issuer"]:r for r in timeline["records"]}
    if len(initial)!=19 or len(timeline["records"])!=19 or set(initial)!=set(gaps):raise ValueError("wrong timeline")
    accepted={}
    def add(r):
        k=r["issuer"]
        if k not in gaps or k in accepted or r["extension_sha256"]!=gaps[k]["extension_sha256"] or r["status"] not in KINDS or r["official_certified"] is not False or r["first_publication_verified"] is not False:raise ValueError("invalid evidence")
        accepted[k]=r
    for r in initial.values():
        if r["status"] in KINDS:add(r)
        elif r["status"]!="ADDITIONAL_INTERVAL_EVIDENCE_REQUIRED":raise ValueError("unknown timeline status")
    for ext in extensions:
        for r in ext.get("records",[ext.get("record")]):
            if r is None:raise ValueError("missing extension")
            if "official_original_verified" in r and r["official_original_verified"] is not True:raise ValueError("unverified extension")
            add(r)
    if set(accepted)!=set(gaps):raise ValueError("unresolved evidence")
    records=[]
    for k,r in sorted(gaps.items()):
        t=tasks[k];e=accepted[k]
        if t["extension_sha256"]!=r["extension_sha256"] or t["trailing_tradable_observations"]!=r["trailing_tradable_observations"]:raise ValueError("task mismatch")
        n=t["additional_consecutive_observations_needed"]
        if n!=max(0,21-t["trailing_tradable_observations"]):raise ValueError("window mismatch")
        kind=e["status"]
        action="EXCLUDE_DELISTED" if kind=="DELISTING_TAIL_RETROSPECTIVELY_EXPLAINED" else "WAIT_DELIST_DECISION" if kind=="PENDING_DELIST_DECISION_HALT_OBSERVED" else "WAIT_CONTIGUOUS_ACTIVE_WINDOW"
        records.append(dict(code=k,extension_sha256=r["extension_sha256"],retrospective_status=kind,action=action,additional_active_sessions_needed=None if action!="WAIT_CONTIGUOUS_ACTIVE_WINDOW" else n,feature_valid=False,eligible_for_trading=False,first_publication_verified=False))
    return dict(asof=agg["target_asof"],universe=3194,feature_valid=3175,feature_invalid=19,retrospective_explained=len(records),unexplained=0,counts=dict(Counter(r["retrospective_status"] for r in records)),actions=dict(Counter(r["action"] for r in records)),records=records,historical_PIT_verified=False,official_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def run(agg,archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("P3 artifact mismatch")
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
        load=lambda n:json.loads(z.read(n+".json"))
        return build(agg,load("p3-refresh-gap-triage"),load("p3-risk-timeline"),[load(n) for n in ("p3-interval-extension","p3-resume-index-extension","p3-delist-timeline","p3-final-resume")])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("aggregate","archive","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.aggregate.read_bytes()),a.archive);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_GAP_DISPOSITION:",json.dumps(r))
