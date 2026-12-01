"""Retry missing originals in audited 2000-issuer scope, excluding unattempted issuers."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="bb110572f7c0b7356f914a1c040bcc825aecb67f1750bde09d52f19d8613a706"
def load(path):
    ledger,=read(path,PIN,["p2-financial-2000-ledger.json"])
    q=build(ledger)
    if ledger["target_issuers"]!=2000 or ledger["attempted_issuers"]!=1400 or q["counts"]!=dict(missing_original=111,unattempted=600,parse_pending=69,review=0,values=1220):raise ValueError("wrong recovery baseline")
    return ledger,q
def execute(ledger,queue,index,out):
    if not set(ledger["missing_attempted"]).isdisjoint(ledger["unattempted"]):raise ValueError("overlapping scope")
    r=run(ledger,queue,index,out)
    r["audit_sha256"]=PIN
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=execute(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_2000_GAP_RETRY:",json.dumps(r))
