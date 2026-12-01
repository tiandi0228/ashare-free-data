"""Plan all remaining issuers in the frozen 3194-issuer research universe."""
import argparse,json,re
from pathlib import Path
from collector.p2_financial_1000_plan import read,UNIVERSE_PIN
from collector.p2_financial_2000_execute import PLAN_PIN
from collector.p2_financial_scale_gap_queue import build as gap_queue
from collector.p2_gap_disposition import safe
BASE_PIN="59a93c6e5e6018d476c4c91420e82c9d863725c59c9f2490fc02bc1491c57f39"
def build(agg,old,ledger,queue):
    for obj in (agg,old,ledger,queue):safe(obj)
    if gap_queue(ledger)!=queue or ledger["attempted_issuers"]!=2000 or ledger["unique_pdf_issuers"]!=1853 or ledger["unique_value_issuers"]!=1726 or queue["counts"]!=dict(missing_original=147,unattempted=0,parse_pending=127,review=0,values=1726):raise ValueError("wrong baseline")
    if agg["target_asof"]!=ledger["asof"] or old["asof"]!=ledger["asof"] or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("universe mismatch")
    universe=[r["code"] for r in agg["results"]]
    prior=old["prior_codes"]+[c for b in old["batches"] for c in b["codes"]]
    accounted={r["code"] for r in ledger["records"]}|set(ledger["missing_attempted"])
    if len(universe)!=3194 or len(set(universe))!=3194 or len(prior)!=2000 or len(set(prior))!=2000 or set(prior)!=accounted or not accounted<=set(universe):raise ValueError("scope mismatch")
    if any(not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c) for c in universe):raise ValueError("unsupported issuer")
    queues={ex:iter(sorted(c for c in universe if c.startswith(ex+".") and c not in accounted)) for ex in ("sh","sz")}
    selected=[]
    while len(selected)<1194:
        before=len(selected)
        for ex in ("sh","sz"):
            c=next(queues[ex],None)
            if c:selected.append(c)
        if len(selected)==before:raise ValueError("insufficient universe")
    if len(selected)!=1194 or len(set(selected))!=1194 or set(selected)&accounted or set(selected)|accounted!=set(universe):raise ValueError("incomplete or overlapping scope")
    batches=[dict(index=i//20+1,codes=selected[i:i+20]) for i in range(0,len(selected),20)]
    if len(batches)!=60 or len(batches[-1]["codes"])!=14:raise ValueError("invalid batch partition")
    return dict(asof=ledger["asof"],target_issuers=3194,prior_codes=sorted(prior),existing_pdf_issuers=1853,existing_value_issuers=1726,new_issuers=1194,batches=batches,baseline_archive_sha256=BASE_PIN,universe_archive_sha256=UNIVERSE_PIN,prior_plan_archive_sha256=PLAN_PIN,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def load_plan(universe,prior_plan,baseline):
    agg,=read(universe,UNIVERSE_PIN,["p2-refresh-aggregate.json"])
    old,=read(prior_plan,PLAN_PIN,["p2-financial-2000-plan.json"])
    ledger,queue=read(baseline,BASE_PIN,["ledger.json","queue.json"])
    return build(agg,old,ledger,queue)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("universe","prior-plan","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=load_plan(a.universe,a.prior_plan,a.baseline);a.out.write_text(json.dumps(r,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_PLAN:",json.dumps({k:v for k,v in r.items() if k not in ("prior_codes","batches")}),"batches=",len(r["batches"]),"last_batch=",len(r["batches"][-1]["codes"]))
