"""Retry only the missing originals introduced by the final 194 issuers."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
BASE="df0de4fcb880c242288bced30968520c48d818ca08365cea60b31c340ef29b78"
SCAN="707d62df1290f79a571ea2acfa489a66c403fffbdb4db0dd71b888639099f755"
def load(baseline,scan):
    old,q=read(baseline,BASE,["ledger.json","queue.json"])
    full,=read(scan,SCAN,["p2-financial-full-market-ledger.json"])
    safe(old);safe(q);safe(full)
    if build(old)!=q or q["counts"]!=dict(missing_original=208,unattempted=194,parse_pending=169,review=0,values=2623):raise ValueError("wrong unified baseline")
    if build(full)["counts"]!=dict(missing_original=341,unattempted=0,parse_pending=170,review=0,values=2683) or full["asof"]!=old["asof"]:raise ValueError("wrong complete scan")
    tail=set(old["unattempted"]);missing=set(full["missing_attempted"])&tail
    new=[r for r in full["records"] if r["code"] in tail]
    if len(tail)!=194 or len(missing)!=34 or len(new)!=160 or sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in new)!=156 or {r["code"] for r in new}|missing!=tail:raise ValueError("incomplete tail partition")
    retry={c for b in q["retry_batches"] for c in b["codes"]}
    if retry!=set(old["missing_attempted"]) or retry&missing or missing&{r["code"] for r in full["records"]}:raise ValueError("unsafe retry scope")
    codes=sorted(missing)
    return dict(asof=old["asof"],batches=[dict(index=i//20+1,codes=codes[i:i+20]) for i in range(0,len(codes),20)],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
def run(plan,index,out,discover=run_codes,parse=extract):
    safe(plan)
    if type(index)!=int or index not in (1,2):raise ValueError("wrong batch")
    codes=plan["batches"][index-1]["codes"];n=20 if index==1 else 14
    if len(codes)!=n or len(set(codes))!=n:raise ValueError("wrong tail scope")
    out.mkdir(parents=True,exist_ok=True)
    d=discover(codes,out/"discovery");safe(d)
    if d["asof"]!=plan["asof"] or d["requested"]!=n or [r["code"] for r in d["records"]]!=codes:raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    p=dict(asof=plan["asof"],records=[],trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
    b=parse(d,out/"batch",p);safe(b)
    if b["asof"]!=plan["asof"] or b["requested"]!=n or [r["code"] for r in b["records"]]!=codes:raise ValueError("extraction scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,indent=2,ensure_ascii=False))
    return dict(asof=plan["asof"],batch_index=index,requested=n,codes=codes,pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],baseline_sha256=BASE,scan_sha256=SCAN,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("baseline","scan","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    r=run(load(a.baseline,a.scan),a.batch_index,a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_FULL_MARKET_TAIL_RETRY:",json.dumps(r))
