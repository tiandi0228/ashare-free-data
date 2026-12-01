"""Append new offline parse gains to the accepted third-recovery ledger."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
BASE="049bed9b13993e1ef652fd4dc020f2675037ad1f68b18bbc7b5c5fbf5740e2a4"
DIAG="6aad8b0066fc3eb7c0c7a666aec8b378b94cee1add1564e6b5a20e9ed323ad28"
SCOPE="8ad339a97eca0b9031190c6635901f3db5a05068ba9618eb4da7961dbc244034"
MEMBER="p2-financial-full-market-extended-layout-audit.json"
def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,DIAG,[MEMBER])
    safe(ledger);safe(q);safe(report)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=89,unattempted=0,parse_pending=183,review=0,values=2922):raise ValueError("wrong baseline")
    if report["baseline_sha256"]!=SCOPE or report["asof"]!=ledger["asof"] or report["requested"]!=39 or report["counts"]!=dict(UNRESOLVED=33,NOW_EXTRACTABLE=6):raise ValueError("wrong diagnostic")
    if len(report["records"])!=39 or len({r["code"] for r in report["records"]})!=39:raise ValueError("wrong diagnostic coverage")
    rows={r["code"]:r for r in ledger["records"]}
    gains=[];unchanged=[]
    for x in report["records"]:
        r=rows[x["code"]]
        if len(r["versions"])!=1:raise ValueError("ambiguous original")
        v=r["versions"][0]
        if v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]:raise ValueError("original mismatch")
        if r["status"]=="VALUES_RESEARCH_ONLY":
            if x["status"]!="NOW_EXTRACTABLE" or v["value_versions"]!=[x["values"]]:raise ValueError("accepted value changed")
            unchanged.append(x["code"]);continue
        if r["status"]!="PDF_ONLY" or v["value_versions"]:raise ValueError("wrong original scope")
        if x["status"]!="NOW_EXTRACTABLE":continue
        if set(x["values"])!=FIELDS:raise ValueError("wrong fields")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[DIAG+":"+MEMBER],"value_versions":[x["values"]]}]}
        gains.append(x["code"])
    if len(gains)!=1 or len(unchanged)!=5:raise ValueError("wrong new gain count")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],"unique_value_issuers":2923,"extended_offline_repair_codes":gains,"extended_offline_repair_archive_sha256":DIAG}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=89,unattempted=0,parse_pending=182,review=0,values=2923):raise ValueError("wrong repaired partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_EXTENDED_LAYOUT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["extended_offline_repair_codes"]}))
