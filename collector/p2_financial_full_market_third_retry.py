"""Retry frozen full-market missing-original queue without touching existing PDFs."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="775612609497909f2a943dde1d02a02142ef93400f42012431f83e846710d10c"
def load(path):
    ledger,q=read(path,PIN,["ledger.json","queue.json"])
    if build(ledger)!=q or q["target_issuers"]!=3194 or q["attempted_issuers"]!=3194 or q["counts"]!=dict(missing_original=121,unattempted=0,parse_pending=179,review=0,values=2894):raise ValueError("invalid audited scope")
    return ledger,q
def execute(ledger,queue,index,out):
    if not set(ledger["missing_attempted"]).isdisjoint(ledger["unattempted"]):raise ValueError("overlapping scope")
    r=run(ledger,queue,index,out)
    r["audit_sha256"]=PIN
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=execute(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_FULL_MARKET_THIRD_RETRY:",json.dumps(r))
