"""Research-only bounded expansion; no provider calls or private writes."""
import argparse,json,hashlib
from pathlib import Path
from collector.p2_gap_disposition import safe
LIMIT=100
BATCH=20
def build(agg,ledger):
    for r in (agg,ledger):safe(r)
    if agg["target_asof"]!="2026-11-25" or ledger["asof"]!="2026-11-25" or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("wrong scope")
    codes=[r["code"] for r in agg["results"]]
    if len(codes)!=3194 or len(set(codes))!=3194:raise ValueError("wrong universe")
    covered={r["code"] for r in ledger["records"]}
    if len(covered)!=ledger["unique_pdf_issuers"] or len(covered)!=len(ledger["records"]) or not covered<=set(codes):raise ValueError("wrong coverage")
    # Preserve observed pilot universe, then expand deterministically with
    # balanced exchange queues rather than exhausting the Shanghai prefix.
    if len(covered)>LIMIT:raise ValueError("pilot exceeds target")
    sh=iter(sorted(c for c in codes if c.startswith("sh.") and c not in covered))
    sz=iter(sorted(c for c in codes if c.startswith("sz.") and c not in covered))
    pending=[]
    while len(covered)+len(pending)<LIMIT:
        before=len(pending)
        for it in (sh,sz):
            c=next(it,None)
            if c and len(covered)+len(pending)<LIMIT:pending.append(c)
        if len(pending)==before:raise ValueError("insufficient issuers")
    batches=[dict(index=i//BATCH+1,codes=pending[i:i+BATCH]) for i in range(0,len(pending),BATCH)]
    return dict(asof=ledger["asof"],target_issuers=LIMIT,existing_pdf_issuers=len(covered),existing_codes=sorted(covered),pending_issuers=len(pending),batches=batches,offline_parser_queue=sorted(r["code"] for r in ledger["records"] if r["status"]!="VALUES_RESEARCH_ONLY"),historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("aggregate","ledger","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=build(json.loads(a.aggregate.read_bytes()),json.loads(a.ledger.read_bytes()));r["ledger_sha256"]=hashlib.sha256(a.ledger.read_bytes()).hexdigest();a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_EXPANSION_PLAN:",json.dumps(r))
