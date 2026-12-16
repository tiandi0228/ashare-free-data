"""Admit exactly one verified BOCOM original replay into the research ledger."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe

BASE="633636e104278e154996631afa4ca2fc8304a2e0ca8281b1b9df04042061c63c"
PIN="b09f3ee4560f2a4ddfaad3b977cd28207426373b9e7ccf4eb658b9d6aa11ecd5"
MEMBER="p2-financial-remaining-original-replay.json"
EXPECTED={"sh.601328"}
SOURCE_SHA="442abf9f2b92f22a66b645ee40661b6f356dfe5ec82ff227f7f4177ae29c0d1f"
ANNOUNCEMENT="1225650048"
VALUES=dict(revenue="215653000000.00",prior_revenue="199645000000.00",
            net_profit="74943000000.00",prior_net_profit="70913000000.00",
            operating_cash_flow="212631000000.00",assets="16476080000000.00",
            liabilities="15150517000000.00")
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=65,review=0,values=3079)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=64,review=0,values=3080)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25":
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=65 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"}:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=1,UNRESOLVED=64)
    if (report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=BASE
        or report["officially_certified"]!=0 or report["requested"]!=65
        or len(records)!=65 or {r["code"] for r in records}!=scope
        or report["counts"]!=counts or dict(Counter(r["status"] for r in records))!=counts):
        raise ValueError("wrong replay scope")
    gains={r["code"] for r in records if r["status"]=="NOW_EXTRACTABLE"}
    if gains!=EXPECTED:raise ValueError("unexpected gain")
    for x in records:
        r=rows[x["code"]]
        if r["status"]!="PDF_ONLY" or r["first_publication_verified"] is not False or len(r["versions"])!=1:
            raise ValueError("wrong pending issuer")
        v=r["versions"][0]
        if (v["value_versions"] or v["source_sha256"]!=x["source_sha256"]
            or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]
            or not x["source"].endswith(".pdf")):
            raise ValueError("original mismatch")
        if x["code"] not in gains:continue
        vals=x["values"]
        if (x["source_sha256"]!=SOURCE_SHA or str(x["announcement_id"])!=ANNOUNCEMENT
            or vals!=VALUES or set(vals)!=FIELDS
            or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values())):
            raise ValueError("invalid BOCOM values or original")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY",
                         "versions":[{**v,"sources":v["sources"]+[PIN+":"+MEMBER],"value_versions":[vals]}]}
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":ledger["unique_value_issuers"]+len(gains),
         "bocom_repair_codes":sorted(gains),"bocom_repair_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=AFTER:raise ValueError("wrong final partition")
    return out,queue

def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,PIN,[MEMBER])
    return accept(ledger,q,report)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_BOCOM_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["bocom_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
