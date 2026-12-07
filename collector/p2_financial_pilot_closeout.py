"""Closeout of pinned 100 issuer research pilot, not evidence of PIT availability."""
import argparse,hashlib,json
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_evidence_ledger import extend
PIN="9b811f9f69e58dbaee29c4777fb23892f650d45d6bf6a14858b71c8a38090dc4"
def gaps(plan,ledger):
    safe(plan);safe(ledger)
    if plan["asof"]!=ledger["asof"]:raise ValueError("wrong cutoff")
    codes=plan["existing_codes"]+[c for b in plan["batches"] for c in b["codes"]]
    if len(codes)!=100 or len(set(codes))!=100:raise ValueError("wrong pilot universe")
    records={r["code"]:r for r in ledger["records"]}
    if len(records)!=len(ledger["records"]) or not set(records)<=set(codes):raise ValueError("wrong ledger scope")
    missing=sorted(set(codes)-set(records))
    parse=sorted(c for c,r in records.items() if r["status"]=="PDF_ONLY")
    conflict=sorted(c for c,r in records.items() if r["status"].endswith("REVIEW"))
    values=sorted(c for c,r in records.items() if r["status"]=="VALUES_RESEARCH_ONLY")
    if len(missing)+len(parse)+len(conflict)+len(values)!=100 or len(values)!=ledger["unique_value_issuers"]:raise ValueError("unaccounted state")
    return dict(asof=plan["asof"],target=100,pdf_issuers=len(records),value_issuers=len(values),missing_pdf=missing,parse_pending=parse,conflicts=conflict,value_codes=values,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def run(plan,ledger,archive):
    for i in (1,2,3,4):ledger=extend(ledger,archive,plan,pin=PIN,batch_index=i)
    return ledger,gaps(plan,ledger)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","ledger","archive","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args()
    l,r=run(json.loads(a.plan.read_bytes()),json.loads(a.ledger.read_bytes()),a.archive)
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"ledger.json").write_text(json.dumps(l,indent=2))
    (a.out/"gaps.json").write_text(json.dumps(r,indent=2))
    print("P2_FINANCIAL_PILOT_CLOSEOUT:",json.dumps(r))
