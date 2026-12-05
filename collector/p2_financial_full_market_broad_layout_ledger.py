"""Append new offline parse gains to the accepted third-recovery ledger."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
BASE="05a6425e68b1cec683a150df3b0d49051da7ef1746984270d4595384f9e0e5fd"
DIAG="8c9fae89270950e8337329c171a29895f0441bc4a06abc8bfd9d01708e701706"
SCOPE=BASE
MEMBER="p2-financial-full-market-broad-layout-audit.json"
def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,DIAG,[MEMBER])
    safe(ledger);safe(q);safe(report)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=182,review=0,values=2937):raise ValueError("wrong baseline")
    if report["baseline_sha256"]!=SCOPE or report["asof"]!=ledger["asof"] or report["requested"]!=122 or report["counts"]!=dict(UNRESOLVED=118,NOW_EXTRACTABLE=4):raise ValueError("wrong diagnostic")
    if len(report["records"])!=122 or len({r["code"] for r in report["records"]})!=122:raise ValueError("wrong diagnostic coverage")
    rows={r["code"]:r for r in ledger["records"]}
    gains=[]
    for x in report["records"]:
        r=rows[x["code"]]
        if len(r["versions"])!=1:raise ValueError("ambiguous original")
        v=r["versions"][0]
        if v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]:raise ValueError("original mismatch")
        if r["status"]!="PDF_ONLY" or v["value_versions"]:raise ValueError("wrong original scope")
        if x["status"]!="NOW_EXTRACTABLE":continue
        if set(x["values"])!=FIELDS:raise ValueError("wrong fields")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[DIAG+":"+MEMBER],"value_versions":[x["values"]]}]}
        gains.append(x["code"])
    if len(gains)!=4:raise ValueError("wrong new gain count")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],"unique_value_issuers":2941,"broad_offline_repair_codes":gains,"broad_offline_repair_archive_sha256":DIAG}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=178,review=0,values=2941):raise ValueError("wrong repaired partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_BROAD_LAYOUT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["broad_offline_repair_codes"]}))
