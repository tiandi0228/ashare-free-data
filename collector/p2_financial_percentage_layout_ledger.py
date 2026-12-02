"""Append new offline parse gains to the accepted third-recovery ledger."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
BASE="5876f43bf32c79c4a9c2ca3d21fcc22af6650fdfef805c1345c72c0b43203c07"
DIAG="28ebcf248185b38a25ab20b6397d8c5bb67b83244ee0fa5da92f13ebcab68c44"
SCOPE="fd4fd239673b813a2048f06a17aaa3fb5b6c754d3646cca341e21ec4924d8438"
MEMBER="p2-financial-duplicate-heading-context.json"
def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,DIAG,[MEMBER])
    safe(ledger);safe(q);safe(report)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=141,review=0,values=2978):raise ValueError("wrong baseline")
    if report["baseline_sha256"]!=SCOPE or report["asof"]!=ledger["asof"] or report["requested"]!=38 or report["counts"]!=dict(UNRESOLVED=4,NOW_EXTRACTABLE=34):raise ValueError("wrong diagnostic")
    if len(report["records"])!=38 or len({r["code"] for r in report["records"]})!=38:raise ValueError("wrong diagnostic coverage")
    rows={r["code"]:r for r in ledger["records"]}
    gains=[]; preserved=[]
    for x in report["records"]:
        r=rows[x["code"]]
        if len(r["versions"])!=1:raise ValueError("ambiguous original")
        v=r["versions"][0]
        if v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]:raise ValueError("original mismatch")
        if r["status"]=="VALUES_RESEARCH_ONLY":
            if x["status"]!="NOW_EXTRACTABLE" or v["value_versions"]!=[x["values"]]:raise ValueError("accepted values regressed")
            preserved.append(x["code"]);continue
        if r["status"]!="PDF_ONLY" or v["value_versions"]:raise ValueError("wrong original scope")
        if x["status"]!="NOW_EXTRACTABLE":continue
        if set(x["values"])!=FIELDS:raise ValueError("wrong fields")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[DIAG+":"+MEMBER],"value_versions":[x["values"]]}]}
        gains.append(x["code"])
    if set(preserved)!={"sh.600739","sh.600970","sh.603939","sz.000008","sz.000039","sz.002054","sz.002749","sz.000605","sz.000718","sz.000893","sz.001283","sz.001388","sz.002004","sz.002192","sz.002517","sz.002539","sz.002546","sz.002575","sz.002671","sz.002723","sz.002748","sz.002772","sz.002832","sz.002857","sz.002910","sz.002930","sz.003035","sz.003816","sz.002301","sz.002322","sz.002378","sz.002407"} or len(preserved)!=32:raise ValueError("wrong preserved scope")
    if set(gains)!={"sz.000407","sz.002409"} or len(gains)!=2:raise ValueError("wrong new gain count")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],"unique_value_issuers":2980,"percentage_offline_repair_codes":gains,"percentage_offline_repair_archive_sha256":DIAG}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=139,review=0,values=2980):raise ValueError("wrong repaired partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_PERCENTAGE_LAYOUT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["percentage_offline_repair_codes"]}))
