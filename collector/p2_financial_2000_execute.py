"""Collect only new issuers from immutable 2000 issuer scope."""
import argparse,json,hashlib,zipfile
from pathlib import Path
from collector.p2_financial_2000_plan import load_plan,read
from collector.p2_gap_disposition import safe
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
PLAN_PIN="ab368dd198bf4e9688ab1010f3db58de1f6f8938bdccb95361c04dabe3e16eb3"
def run(plan,index,out,discover=run_codes,parse=extract):
    safe(plan)
    matches=[b for b in plan["batches"] if b["index"]==index]
    if type(index)!=int or len(matches)!=1:raise ValueError("invalid batch")
    codes=matches[0]["codes"]
    if len(codes)!=20 or len(set(codes))!=20 or set(codes)&set(plan["prior_codes"]):raise ValueError("unsafe scope")
    out.mkdir(parents=True,exist_ok=True)
    d=discover(codes,out/"discovery");safe(d)
    if d["asof"]!=plan["asof"] or d["requested"]!=20 or [r["code"] for r in d["records"]]!=codes:raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    p=dict(asof=plan["asof"],records=[],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
    b=parse(d,out/"batch",p);safe(b)
    if b["asof"]!=plan["asof"] or b["requested"]!=20 or [r["code"] for r in b["records"]]!=codes:raise ValueError("extraction scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,indent=2,ensure_ascii=False))
    return dict(asof=plan["asof"],batch_index=index,requested=20,codes=codes,pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],plan_archive_sha256=PLAN_PIN,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","universe","prior-plan","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    plan,=read(a.plan,PLAN_PIN,["p2-financial-2000-plan.json"])
    if plan!=load_plan(a.universe,a.prior_plan,a.baseline):raise ValueError("plan mismatch")
    r=run(plan,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_2000_EXECUTE:",json.dumps(r))
