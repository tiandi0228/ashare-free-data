"""Deterministic 500 issuer research scope; preserve the original pilot."""
import argparse,json,hashlib,re
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_pilot_closeout import gaps
def build(agg,old,ledger):
    safe(agg);safe(old);safe(ledger)
    receipt=gaps(old,ledger)
    if agg["target_asof"]!=ledger["asof"] or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("wrong universe")
    codes=[r["code"] for r in agg["results"]]
    if len(codes)!=3194 or len(set(codes))!=3194:raise ValueError("duplicate universe")
    pilot=old["existing_codes"]+[c for b in old["batches"] for c in b["codes"]]
    if len(pilot)!=100 or len(set(pilot))!=100 or not set(pilot)<=set(codes):raise ValueError("wrong original pilot")
    queues={ex:iter(sorted(c for c in codes if c.startswith(ex+".") and c not in pilot)) for ex in ("sh","sz")}
    selected=[]
    while len(selected)<400:
        before=len(selected)
        for ex in ("sh","sz"):
            c=next(queues[ex],None)
            if c and len(selected)<400:
                if not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c):raise ValueError("unsupported issuer")
                selected.append(c)
        if len(selected)==before:raise ValueError("insufficient candidates")
    return dict(asof=ledger["asof"],target_issuers=500,original_pilot_codes=sorted(pilot),existing_pdf_issuers=receipt["pdf_issuers"],existing_value_issuers=receipt["value_issuers"],missing_original_pilot=receipt["missing_pdf"],offline_parser_queue=receipt["parse_pending"],new_issuers=400,batches=[dict(index=i//20+1,codes=selected[i:i+20]) for i in range(0,400,20)],historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("aggregate","pilot-plan","ledger","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda x:json.loads(x.read_bytes())
    r=build(load(a.aggregate),load(a.pilot_plan),load(a.ledger))
    r["ledger_sha256"]=hashlib.sha256(a.ledger.read_bytes()).hexdigest()
    a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_SCALE_PLAN:",json.dumps({k:v for k,v in r.items() if k not in ("batches","original_pilot_codes")},ensure_ascii=False), "batches=",len(r["batches"]))
