"""Retry frozen full-market missing-original queue without touching existing PDFs."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="64aae098e491c1f2b2d91b7a43fc6cc80c59083bed5a0be5c20e7ddbbf350cbb"
def load(path):
    ledger,q=read(path,PIN,["ledger.json","queue.json"])
    if build(ledger)!=q or q["target_issuers"]!=3194 or q["attempted_issuers"]!=2400 or q["counts"]!=dict(missing_original=202,unattempted=794,parse_pending=143,review=0,values=2055):raise ValueError("invalid audited scope")
    return ledger,q
def execute(ledger,queue,index,out):
    if not set(ledger["missing_attempted"]).isdisjoint(ledger["unattempted"]):raise ValueError("overlapping scope")
    r=run(ledger,queue,index,out)
    r["audit_sha256"]=PIN
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=execute(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_FULL_MARKET_GAP_RETRY:",json.dumps(r))
