"""Retry only still-missing originals after two deduplicated recovery passes."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="49bba7fec326ac653a8cc2dce7aab7f4fcbc970ee8ae6e9bf70324376b28ff1f"
def load(path):
    ledger,q=read(path,PIN,["ledger.json","queue.json"])
    if build(ledger)!=q or ledger["attempted_issuers"]!=1000 or q["counts"]!=dict(missing_original=44,unattempted=0,parse_pending=57,review=0,values=899):raise ValueError("wrong recovery baseline")
    return ledger,q
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=run(l,q,a.batch_index,a.out);r["audit_sha256"]=PIN
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_1000_FINAL_GAP_RETRY:",json.dumps(r))
