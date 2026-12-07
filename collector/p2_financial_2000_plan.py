"""Expand the audited research scope to 2000 issuers; no trading authorization."""
import argparse,json,re
from pathlib import Path
from collector.p2_financial_1000_plan import read,UNIVERSE_PIN
from collector.p2_financial_1000_execute import PLAN_PIN
from collector.p2_financial_scale_gap_queue import build as gap_queue
from collector.p2_gap_disposition import safe
BASE_PIN="1ce2a725b9e9b94dff67b41edbfe57f8fe843cc3ed2ff4944eb9083005f4f9ed"
def build(agg,old,ledger,queue):
    for obj in (agg,old,ledger,queue):safe(obj)
    if gap_queue(ledger)!=queue or ledger["attempted_issuers"]!=1000 or ledger["unique_pdf_issuers"]!=969 or ledger["unique_value_issuers"]!=912 or queue["counts"]!=dict(missing_original=31,unattempted=0,parse_pending=57,review=0,values=912):raise ValueError("wrong baseline")
    if agg["target_asof"]!=ledger["asof"] or old["asof"]!=ledger["asof"] or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("universe mismatch")
    universe=[r["code"] for r in agg["results"]]
    prior=old["prior_codes"]+[c for b in old["batches"] for c in b["codes"]]
    accounted={r["code"] for r in ledger["records"]}|set(ledger["missing_attempted"])
    if len(universe)!=3194 or len(set(universe))!=3194 or len(prior)!=1000 or len(set(prior))!=1000 or set(prior)!=accounted or not accounted<=set(universe):raise ValueError("scope mismatch")
    if any(not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c) for c in universe):raise ValueError("unsupported issuer")
    queues={ex:iter(sorted(c for c in universe if c.startswith(ex+".") and c not in accounted)) for ex in ("sh","sz")}
    selected=[]
    while len(selected)<1000:
        before=len(selected)
        for ex in ("sh","sz"):
            c=next(queues[ex],None)
            if c and len(selected)<1000:selected.append(c)
        if len(selected)==before:raise ValueError("insufficient universe")
    if len(set(selected))!=1000 or set(selected)&accounted:raise ValueError("overlap")
    return dict(asof=ledger["asof"],target_issuers=2000,prior_codes=sorted(prior),existing_pdf_issuers=969,existing_value_issuers=912,new_issuers=1000,batches=[dict(index=i//20+1,codes=selected[i:i+20]) for i in range(0,1000,20)],baseline_archive_sha256=BASE_PIN,universe_archive_sha256=UNIVERSE_PIN,prior_plan_archive_sha256=PLAN_PIN,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def load_plan(universe,prior_plan,baseline):
    agg,=read(universe,UNIVERSE_PIN,["p2-refresh-aggregate.json"])
    old,=read(prior_plan,PLAN_PIN,["p2-financial-1000-plan.json"])
    ledger,queue=read(baseline,BASE_PIN,["ledger.json","queue.json"])
    return build(agg,old,ledger,queue)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("universe","prior-plan","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=load_plan(a.universe,a.prior_plan,a.baseline);a.out.write_text(json.dumps(r,indent=2))
    print("P2_FINANCIAL_2000_PLAN:",json.dumps({k:v for k,v in r.items() if k not in ("prior_codes","batches")}),"batches=",len(r["batches"]))
