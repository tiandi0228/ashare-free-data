"""Deterministic 1000 issuer research expansion from immutable 500 issuer evidence."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_gap_queue import build as gap_queue
UNIVERSE_PIN="9b84e9e2d242946232dfa2cf35a2cad7962268235420ad1fe8dc3d5040d92b20"
LEDGER_PIN="425469010909e50795c79841248abbde9ac2e278211c30ff630f87f1c540bfee"
def read(path,pin,names):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
    with zipfile.ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        return [json.loads(z.read(n)) for n in names]
def build(agg,old,ledger,queue):
    for o in (agg,old,ledger,queue):safe(o)
    if gap_queue(ledger)!=queue or ledger["attempted_issuers"]!=500 or ledger["unique_pdf_issuers"]!=486 or ledger["unique_value_issuers"]!=445:raise ValueError("invalid baseline")
    if agg["target_asof"]!=ledger["asof"] or old["asof"]!=ledger["asof"] or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("universe mismatch")
    universe=[r["code"] for r in agg["results"]]
    prior=old["original_pilot_codes"]+[c for b in old["batches"] for c in b["codes"]]
    accounted={r["code"] for r in ledger["records"]}|set(ledger["missing_attempted"])
    if len(universe)!=3194 or len(set(universe))!=3194 or len(prior)!=500 or len(set(prior))!=500 or set(prior)!=accounted or not accounted<=set(universe):raise ValueError("issuer mismatch")
    if any(not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c) for c in universe):raise ValueError("unsupported issuer")
    queues={ex:iter(sorted(c for c in universe if c.startswith(ex+".") and c not in accounted)) for ex in ("sh","sz")}
    selected=[]
    while len(selected)<500:
        before=len(selected)
        for ex in ("sh","sz"):
            c=next(queues[ex],None)
            if c and len(selected)<500:selected.append(c)
        if len(selected)==before:raise ValueError("insufficient issuers")
    return dict(asof=ledger["asof"],target_issuers=1000,prior_codes=sorted(prior),existing_pdf_issuers=486,existing_value_issuers=445,new_issuers=500,batches=[dict(index=i//20+1,codes=selected[i:i+20]) for i in range(0,500,20)],baseline_archive_sha256=LEDGER_PIN,universe_archive_sha256=UNIVERSE_PIN,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def load_plan(universe,baseline):
    agg,old=read(universe,UNIVERSE_PIN,["p2-refresh-aggregate.json","p2-financial-scale-plan.json"])
    ledger,queue=read(baseline,LEDGER_PIN,["ledger.json","queue.json"])
    return build(agg,old,ledger,queue)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("universe","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=load_plan(a.universe,a.baseline);a.out.write_text(json.dumps(r,indent=2))
    print("P2_FINANCIAL_1000_PLAN:",json.dumps({k:v for k,v in r.items() if k not in ("prior_codes","batches")}),"batches=",len(r["batches"]))
