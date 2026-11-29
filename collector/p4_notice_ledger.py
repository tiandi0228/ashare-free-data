"""Consolidate all directional notice evidence; no promotion to official limit proof."""
import argparse,hashlib,json,re
from pathlib import Path

def safe(r,asof):
    if r["asof"]!=asof or r["trade_gate"]!="BLOCKED" or r["orders"]!=[] or r["executable_candidates"]!=[] or r["official_limit_certified"]!=0 or r["historical_PIT_verified"] is not False:raise ValueError("unsafe or mismatched report")

def build(queue,leads,batches,roots):
    asof=queue["asof"]
    for r in (queue,leads,*batches):safe(r,asof)
    tasks={}
    for t in queue["tasks"]:
        if t["priority"]!="P1_DIRECTIONAL":continue
        key=(t["code"],t["day"])
        if key in tasks:raise ValueError("duplicate task")
        tasks[key]=t
    if len(tasks)!=23 or len(batches)!=4 or len(roots)!=5:raise ValueError("unexpected scope")
    seen={}
    def accept(r,root,verified,baseline=False):
        key=(r["code"],r["day"])
        if key in seen or key not in tasks:raise ValueError("duplicate or unknown evidence")
        t=tasks[key]
        if not baseline and r["extension_sha256"]!=t["extension_sha256"]:raise ValueError("vendor digest mismatch")
        if any(r.get(k) is not False for k in ("official_limit_verified","first_publication_verified","fill_verified")):raise ValueError("unsafe promotion")
        out=dict(code=key[0],day=key[1],extension_sha256=t["extension_sha256"],notice_original_verified=verified,official_limit_verified=False,first_publication_verified=False,fill_verified=False)
        if verified:
            name=r["file"]
            if Path(name).name!=name or not re.fullmatch(r"[a-f0-9]{64}",r["source_sha256"]):raise ValueError("invalid receipt")
            raw=(root/name).read_bytes()
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("PDF digest mismatch")
            out.update(source_sha256=r["source_sha256"],url=r["url"],file=name)
        else:out["attempts"]=r.get("attempts",[])
        seen[key]=out
    if len(leads["records"])!=5 or leads["original_notice_leads"]!=5:raise ValueError("baseline mismatch")
    for r in leads["records"]:accept(r,roots[0],True,True)
    for batch,root in zip(batches,roots[1:]):
        if len(batch["records"])!=batch["attempted"] or not 1<=batch["attempted"]<=5:raise ValueError("batch size mismatch")
        if sum(r["original_notice_verified"] is True for r in batch["records"])!=batch["original_notice_leads_added"]:raise ValueError("batch count mismatch")
        for r in batch["records"]:
            if type(r["original_notice_verified"]) is not bool:raise ValueError("invalid flag")
            accept(r,root,r["original_notice_verified"])
    if set(seen)!=set(tasks):raise ValueError("incomplete attempted scope")
    records=[seen[k] for k in tasks]
    missing=[r for r in records if not r["notice_original_verified"]]
    return dict(asof=asof,source_artifact_sha256=queue["source_artifact_sha256"],priority_targets=23,notice_original_verified=23-len(missing),remaining_notice_tasks=len(missing),remaining=missing,records=records,official_limit_certified=0,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("queue","leads","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--batches",nargs=4,type=Path,required=True);p.add_argument("--roots",nargs=5,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes());r=build(load(a.queue),load(a.leads),[load(x) for x in a.batches],a.roots);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_NOTICE_LEDGER:",json.dumps({k:v for k,v in r.items() if k!="records"}))
