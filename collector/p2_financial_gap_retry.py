"""Bounded retry for exact missing originals; research only."""
import argparse,json,hashlib
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_pilot_closeout import gaps
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
def validate(plan,ledger,report):
    safe(report)
    if gaps(plan,ledger)!=report:raise ValueError("gap receipt mismatch")
    codes=report["missing_pdf"]
    if not 0<=len(codes)<=20 or len(set(codes))!=len(codes):raise ValueError("unbounded retry")
    return codes
def run(plan,ledger,report,out,discover=run_codes,parse=extract):
    codes=validate(plan,ledger,report);out.mkdir(parents=True,exist_ok=True)
    if not codes:return dict(asof=report["asof"],requested=0,codes=[],pdf_captured=0,generic_extracted=0,records=[],officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    d=discover(codes,out/"discovery");safe(d)
    if [r["code"] for r in d["records"]]!=codes or d["requested"]!=len(codes):raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    pilot=dict(asof=report["asof"],records=[],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
    b=parse(d,out/"batch",pilot);safe(b)
    if [r["code"] for r in b["records"]]!=codes or b["requested"]!=len(codes):raise ValueError("batch scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,indent=2,ensure_ascii=False))
    return dict(asof=report["asof"],requested=len(codes),codes=codes,pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],records=[dict(code=r["code"],status=r["status"]) for r in b["records"]],officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","ledger","gaps","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda x:json.loads(x.read_bytes())
    r=run(load(a.plan),load(a.ledger),load(a.gaps),a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_GAP_RETRY:",json.dumps(r))
