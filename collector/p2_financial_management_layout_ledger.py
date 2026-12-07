"""Append new offline parse gains to the accepted third-recovery ledger."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
BASE="fd4fd239673b813a2048f06a17aaa3fb5b6c754d3646cca341e21ec4924d8438"
DIAG="6c3f6ee866521c78f7737350d23099c65812654268173fc5354c8f1abf4b38e8"
SCOPE=BASE
MEMBER="p2-financial-duplicate-heading-context.json"
def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,DIAG,[MEMBER])
    safe(ledger);safe(q);safe(report)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=173,review=0,values=2946):raise ValueError("wrong baseline")
    if report["baseline_sha256"]!=SCOPE or report["asof"]!=ledger["asof"] or report["requested"]!=38 or report["counts"]!=dict(UNRESOLVED=32,NOW_EXTRACTABLE=6):raise ValueError("wrong diagnostic")
    if len(report["records"])!=38 or len({r["code"] for r in report["records"]})!=38:raise ValueError("wrong diagnostic coverage")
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
    if set(gains)!={"sh.600739","sh.600970","sh.603939","sz.000008","sz.002054","sz.002749"} or len(gains)!=6:raise ValueError("wrong new gain count")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],"unique_value_issuers":2952,"management_offline_repair_codes":gains,"management_offline_repair_archive_sha256":DIAG}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=167,review=0,values=2952):raise ValueError("wrong repaired partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_MANAGEMENT_LAYOUT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["management_offline_repair_codes"]}))
