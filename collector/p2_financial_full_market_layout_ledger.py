"""Merge only verified offline parse gains, retaining original PDF provenance."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
BASE="cc285983a8494f94cdf334951f6210ac2c677d6ec99dec0576ab6c1b86af6aba"
DIAG="3f97133db36dcdf2fa85721a0545446a94b4865a8bd3d2feacff1aa01c77285a"
SCOPE="842f9c7915bad1d2be1135c72d4cbe5b8db7354220430a46bb34e2b347d350f5"
def run(baseline,diagnostic):
    ledger,=read(baseline,BASE,["p2-financial-full-market-ledger.json"])
    report,=read(diagnostic,DIAG,["p2-financial-full-market-layout-audit.json"])
    safe(ledger);safe(report)
    if build(ledger)["counts"]!=dict(missing_original=231,unattempted=594,parse_pending=150,review=0,values=2219):raise ValueError("wrong baseline")
    if report["baseline_sha256"]!=SCOPE or report["asof"]!=ledger["asof"] or report["requested"]!=16 or report["counts"]!=dict(UNRESOLVED=11,NOW_EXTRACTABLE=5):raise ValueError("wrong diagnostic")
    rows={r["code"]:r for r in ledger["records"]}
    if len(report["records"])!=16 or len({r["code"] for r in report["records"]})!=16:raise ValueError("wrong diagnostic coverage")
    gains=[]
    for x in report["records"]:
        r=rows[x["code"]]
        if r["status"]!="PDF_ONLY" or len(r["versions"])!=1:raise ValueError("wrong original scope")
        v=r["versions"][0]
        if v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"] or v["value_versions"]:raise ValueError("original mismatch")
        if x["status"]!="NOW_EXTRACTABLE":continue
        if set(x["values"])!=FIELDS:raise ValueError("wrong extracted fields")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[DIAG+":p2-financial-full-market-layout-audit.json"],"value_versions":[x["values"]]}]}
        gains.append(x["code"])
    if len(gains)!=5:raise ValueError("wrong gain count")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],"unique_value_issuers":2224,"offline_repair_codes":sorted(gains),"offline_repair_archive_sha256":DIAG}
    q=build(out)
    if q["counts"]!=dict(missing_original=231,unattempted=594,parse_pending=145,review=0,values=2224):raise ValueError("wrong repaired partition")
    return out,q
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_LAYOUT_LEDGER:",json.dumps(q["counts"]))
