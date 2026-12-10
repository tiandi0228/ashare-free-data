"""Accept exactly one pinned ICBC research-only recovery, preserving prior ledger."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe

BASE="5088dc4d51e47069f20466611fd19e16cc360c46867bd0ac48447f7f2a1547a7"
PIN="ae8e49a27b67c042d79e63fe4e19db174aa6496259903d70867afad0a6df116f"
CODE="sh.601398"
ID="1225648464"
DIGEST="28d66dd87cfc1e9b0258080ca85c5f65b877a3ea1947fe341b7e80e10f87454a"
EXPECTED=dict(revenue="695947000000.00",prior_revenue="640028000000.00",net_profit="288278000000.00",prior_net_profit="271882000000.00",operating_cash_flow="1544650000000.00",assets="57823437000000.00",liabilities="53423272000000.00")

def run(baseline,archive):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=51,unattempted=0,parse_pending=77,review=0,values=3066):
        raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"])
    quarantine=ledger["candidate_recovery_quarantine"]
    if CODE not in missing or any(x["code"]==CODE for x in ledger["records"]) or len(quarantine)!=1 or quarantine[0]["code"]!=CODE:
        raise ValueError("wrong scope")
    report,=read(archive,PIN,["report.json"]);safe(report)
    if report["asof"]!=ledger["asof"] or report["requested"]!=1 or report["values"]!=1 or report["officially_certified"]!=0 or len(report["records"])!=1:
        raise ValueError("wrong replay")
    receipt=report["records"][0]
    if receipt!=dict(code=CODE,announcement_id=ID,source_sha256=DIGEST,eligible_for_trading=False,first_publication_verified=False,status="VALUES_RESEARCH_ONLY",values=EXPECTED):
        raise ValueError("wrong receipt")
    name=f"{CODE}-{ID}.pdf"
    with zipfile.ZipFile(archive) as z:
        if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
        raw=z.read(name)
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError("wrong original")
    gains=merge([dict(code=CODE,announcement_id=ID,source_sha256=DIGEST,source=PIN+":"+name,values=EXPECTED)])
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda x:x["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+1,"unique_value_issuers":3067,"missing_attempted":sorted(missing-{CODE}),"candidate_recovery_quarantine":[],"financial_icbc_replay_codes":[CODE],"financial_icbc_replay_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=77,review=0,values=3067):raise ValueError("wrong final partition")
    return out,queue

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_ICBC_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["financial_icbc_replay_codes"]}))
