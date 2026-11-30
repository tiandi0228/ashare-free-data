"""One bounded expansion batch; no schedule, private writes, or trading."""
import argparse,hashlib,json
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_expansion_plan import build
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
def validate(plan,agg,ledger,ledger_sha,batch_index=1):
    safe(plan)
    expected=build(agg,ledger)
    if plan.get("ledger_sha256")!=ledger_sha or {k:v for k,v in plan.items() if k!="ledger_sha256"}!=expected:raise ValueError("plan not derived from pinned ledger")
    matches=[b for b in expected["batches"] if b["index"]==batch_index]
    if type(batch_index)!=int or len(matches)!=1:raise ValueError("missing requested batch")
    codes=matches[0]["codes"]
    if len(codes)!=20 or set(codes)&set(expected["existing_codes"]):raise ValueError("unsafe batch")
    return codes
def run(plan,agg,ledger,ledger_sha,out,discover=run_codes,parse=extract,batch_index=1):
    codes=validate(plan,agg,ledger,ledger_sha,batch_index)
    out.mkdir(parents=True,exist_ok=True)
    d=discover(codes,out/"discovery")
    safe(d)
    if [r["code"] for r in d["records"]]!=codes or d["requested"]!=20:raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,ensure_ascii=False,indent=2))
    pilot=dict(asof=plan["asof"],records=[],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
    b=parse(d,out/"batch",pilot);safe(b)
    if [r["code"] for r in b["records"]]!=codes or b["requested"]!=20:raise ValueError("batch scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,ensure_ascii=False,indent=2))
    return dict(asof=plan["asof"],batch_index=batch_index,requested=20,codes=codes,index_discovered=d["single_report_discovered"],pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],previous_pdf_issuers=ledger["unique_pdf_issuers"],previous_value_issuers=ledger["unique_value_issuers"],officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","aggregate","ledger","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--batch-index",type=int,default=1)
    a=p.parse_args();raw=a.ledger.read_bytes()
    r=run(json.loads(a.plan.read_bytes()),json.loads(a.aggregate.read_bytes()),json.loads(raw),hashlib.sha256(raw).hexdigest(),a.out,batch_index=a.batch_index)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_EXPANSION_EXECUTE:",json.dumps(r))
