"""Retry frozen full-market missing-original queue without touching existing PDFs."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="48796422f0783274143fbed6b19421216749aa7525ebf194e657cffa996e6589"
def load(path):
    ledger,q=read(path,PIN,["ledger.json","queue.json"])
    if build(ledger)!=q or q["target_issuers"]!=3194 or q["attempted_issuers"]!=3194 or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=77,review=0,values=3042):raise ValueError("invalid audited scope")
    codes=[c for b in q["retry_batches"] for c in b["codes"]]
    if len(codes)!=75 or len(set(codes))!=75 or set(codes)!=set(ledger["missing_attempted"]) or set(codes)&{r["code"] for r in ledger["records"]} or [len(b["codes"]) for b in q["retry_batches"]]!=[20,20,20,15]:
        raise ValueError("wrong retry scope")
    return ledger,q
def execute(ledger,queue,index,out):
    if not set(ledger["missing_attempted"]).isdisjoint(ledger["unattempted"]):raise ValueError("overlapping scope")
    r=run(ledger,queue,index,out)
    r["audit_sha256"]=PIN
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=execute(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_REMAINING_MISSING_RETRY:",json.dumps(r))
