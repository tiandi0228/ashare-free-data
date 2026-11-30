"""Execute one bounded scale batch against a verified 100-issuer ledger."""
import argparse,hashlib,json
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_plan import build
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
def validate(plan,agg,pilot,ledger,ledger_sha,index):
    safe(plan)
    expected=build(agg,pilot,ledger)
    if plan.get("ledger_sha256")!=ledger_sha or {k:v for k,v in plan.items() if k!="ledger_sha256"}!=expected:raise ValueError("unverified scale plan")
    matches=[b for b in expected["batches"] if b["index"]==index]
    if type(index)!=int or len(matches)!=1:raise ValueError("invalid batch")
    codes=matches[0]["codes"]
    if len(codes)!=20 or len(set(codes))!=20 or set(codes)&set(expected["original_pilot_codes"]):raise ValueError("unsafe scope")
    return codes
def run(plan,agg,pilot,ledger,ledger_sha,index,out,discover=run_codes,parse=extract):
    codes=validate(plan,agg,pilot,ledger,ledger_sha,index)
    out.mkdir(parents=True,exist_ok=True)
    d=discover(codes,out/"discovery");safe(d)
    if d["asof"]!=plan["asof"] or d["requested"]!=20 or [r["code"] for r in d["records"]]!=codes:raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    p=dict(asof=plan["asof"],records=[],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
    b=parse(d,out/"batch",p);safe(b)
    if b["asof"]!=plan["asof"] or b["requested"]!=20 or [r["code"] for r in b["records"]]!=codes:raise ValueError("extraction scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,indent=2,ensure_ascii=False))
    return dict(asof=plan["asof"],batch_index=index,requested=20,codes=codes,pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],index_discovered=d["single_report_discovered"],ledger_sha256=ledger_sha,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","aggregate","pilot-plan","ledger","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--batch-index",type=int,required=True)
    a=p.parse_args();load=lambda x:json.loads(x.read_bytes())
    r=run(load(a.plan),load(a.aggregate),load(a.pilot_plan),load(a.ledger),hashlib.sha256(a.ledger.read_bytes()).hexdigest(),a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_SCALE_EXECUTE:",json.dumps(r))
