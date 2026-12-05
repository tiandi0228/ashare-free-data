"""Build exact missing/original and offline parse queues for the full-market universe."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
PIN="842f9c7915bad1d2be1135c72d4cbe5b8db7354220430a46bb34e2b347d350f5"
def run(archive):
    ledger,=read(archive,PIN,["p2-financial-full-market-ledger.json"])
    queue=build(ledger)
    if queue["target_issuers"]!=3194 or queue["attempted_issuers"]!=2400 or queue["counts"]!=dict(missing_original=202,unattempted=794,parse_pending=143,review=0,values=2055):raise ValueError("wrong gap baseline")
    retry=[c for b in queue["retry_batches"] for c in b["codes"]]
    offline=[c for b in queue["offline_batches"] for c in b["codes"]]
    if len(retry)!=202 or len(offline)!=143 or len(set(retry+offline))!=345 or set(retry+offline)&set(ledger["unattempted"]) or any(not 1<=len(b["codes"])<=20 for b in queue["retry_batches"]+queue["offline_batches"]):raise ValueError("unsafe queue scope")
    return ledger,queue
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=run(a.archive);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_GAP_AUDIT:",json.dumps(q["counts"]))
