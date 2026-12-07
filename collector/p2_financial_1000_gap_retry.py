"""Retry missing financial originals against a pinned expansion ledger only."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
from collector.p2_gap_disposition import safe
PIN="18b82b364d2c777fe740f9fe87789c3e0f21e98d455980452532ca6cecaafc38"
def load(archive):
    ledger,=read(archive,PIN,["p2-financial-1000-ledger.json"])
    safe(ledger)
    q=build(ledger)
    if ledger["target_issuers"]!=1000 or ledger["attempted_issuers"]!=900 or q["counts"]!=dict(missing_original=89,unattempted=100,parse_pending=51,review=0,values=760):raise ValueError("wrong retry baseline")
    return ledger,q
def execute(ledger,queue,index,out):
    r=run(ledger,queue,index,out)
    r["audit_sha256"]=PIN
    return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=execute(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2))
    print("P2_FINANCIAL_1000_GAP_RETRY:",json.dumps(r))
