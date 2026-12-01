"""Build exact missing/original and offline parse queues for the full-market universe."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
PIN="35f6fcb604676b14c1e306189fbd38d66d1659029ae607b53e532306154176df"
def run(archive):
    ledger,=read(archive,PIN,["p2-financial-full-market-ledger.json"])
    queue=build(ledger)
    if queue["target_issuers"]!=3194 or queue["attempted_issuers"]!=2200 or queue["counts"]!=dict(missing_original=172,unattempted=994,parse_pending=136,review=0,values=1892):raise ValueError("wrong gap baseline")
    retry=[c for b in queue["retry_batches"] for c in b["codes"]]
    offline=[c for b in queue["offline_batches"] for c in b["codes"]]
    if len(retry)!=172 or len(offline)!=136 or len(set(retry+offline))!=308 or set(retry+offline)&set(ledger["unattempted"]) or any(not 1<=len(b["codes"])<=20 for b in queue["retry_batches"]+queue["offline_batches"]):raise ValueError("unsafe queue scope")
    return ledger,queue
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=run(a.archive);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_GAP_AUDIT:",json.dumps(q["counts"]))
