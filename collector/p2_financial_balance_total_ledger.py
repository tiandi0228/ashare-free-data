"""Admit five pinned balance statement originals without recounting seven prior gains."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
from collector import p2_financial_bocom_repair_ledger as bocom
from collector import p2_financial_liability_wrap_repair_ledger as wrap
from collector import p2_financial_bank_revenue_scope_ledger as revenue
from collector import p2_financial_bank_profit_cash_scope_ledger as bank

BASE="51682e5f463ce1f610f3a6c23db4e126402f3d0584b5210f22b887782a2a20eb"
PIN="17f740970d686ae809705a234b9c0e638b01b46ffdfcdd64f401b6aefcf5eec9"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.600036": [
        "41330517043bdff6350195aec6efad906555f3268aaa8dd386cf7257b0531d7c",
        "1225649239",
        {
            "revenue": "264852000000.00",
            "prior_revenue": "251420000000.00",
            "net_profit": "117152000000.00",
            "prior_net_profit": "114537000000.00",
            "operating_cash_flow": "146188000000.00",
            "assets": "13760456000000.00",
            "liabilities": "12369990000000.00"
        }
    ],
    "sh.601212": [
        "c59b4cb1a106bab108ead500a88c30abfb2682333a8fe87213f1300a897d2f9a",
        "1225644731",
        {
            "revenue": "77183216871.84",
            "prior_revenue": "72643271414.35",
            "net_profit": "1714048916.52",
            "prior_net_profit": "390956529.85",
            "operating_cash_flow": "-1699522762.61",
            "assets": "60767441079.72",
            "liabilities": "41342945053.39"
        }
    ],
    "sh.601997": [
        "3807577017d6defabed849368a71f24c39856f6ddd48435389c9544ad8a2bd4b",
        "1225649715",
        {
            "revenue": "10616247000.00",
            "prior_revenue": "9435336000.00",
            "net_profit": "3609838000.00",
            "prior_net_profit": "3981232000.00",
            "operating_cash_flow": "33466738000.00",
            "assets": "773407707000.00",
            "liabilities": "698779309000.00"
        }
    ],
    "sz.000601": [
        "b5cfe5c790dec86bc2b70948984cce39e4c837f44f3621da4c2824285fadde84",
        "1225618453",
        {
            "revenue": "3864258935.78",
            "prior_revenue": "3643623616.90",
            "net_profit": "298507871.08",
            "prior_net_profit": "184286791.69",
            "operating_cash_flow": "901354752.97",
            "assets": "12830981176.04",
            "liabilities": "8180254381.09"
        }
    ],
    "sz.002966": [
        "674532be502e763faf6c599e95b5cf23c76735640aa0b57dbd4cb8a1b7061869",
        "1225636414",
        {
            "revenue": "10691174035.00",
            "prior_revenue": "9477267299.00",
            "net_profit": "5038878672.00",
            "prior_net_profit": "4651626968.00",
            "operating_cash_flow": "23812570414.00",
            "assets": "881503358765.00",
            "liabilities": "813731959277.00"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**bank.PRIOR,**{c:(*v,bank.PIN) for c,v in bank.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=58,review=0,values=3086)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=53,review=0,values=3091)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN
        or ledger["bank_profit_cash_scope_repair_codes"]!=sorted(bank.EXPECTED) or ledger["bank_profit_cash_scope_repair_sha256"]!=bank.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=58 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=12,UNRESOLVED=53)
    # The replay used the earlier pinned 65-issuer scope. All seven prior gains
    # must match their already admitted values and original evidence exactly.
    if (report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=bocom.BASE
        or report["officially_certified"]!=0 or report["requested"]!=65
        or len(records)!=65 or {r["code"] for r in records}!=scope|PREVIOUS
        or report["counts"]!=counts or dict(Counter(r["status"] for r in records))!=counts):
        raise ValueError("wrong replay scope")
    gains={r["code"] for r in records if r["status"]=="NOW_EXTRACTABLE"}
    if gains!=EXPECTED|PREVIOUS:raise ValueError("unexpected gain")
    for x in records:
        r=rows[x["code"]]
        if r["first_publication_verified"] is not False or len(r["versions"])!=1:
            raise ValueError("wrong issuer evidence")
        v=r["versions"][0]
        if (v["source_sha256"]!=x["source_sha256"]
            or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]
            or not x["source"].endswith(".pdf")):
            raise ValueError("original mismatch")
        if x["code"] in PREVIOUS:
            sha,announcement,values,pin=PRIOR[x["code"]]
            if (r["status"]!="VALUES_RESEARCH_ONLY" or v["value_versions"]!=[values]
                or x["values"]!=values or x["source_sha256"]!=sha
                or str(x["announcement_id"])!=announcement
                or pin+":"+MEMBER not in v["sources"]):
                raise ValueError("prior evidence changed")
            continue
        if r["status"]!="PDF_ONLY" or v["value_versions"]:
            raise ValueError("wrong pending issuer")
        if x["code"] not in EXPECTED:continue
        vals=x["values"]
        sha,announcement,values=EVIDENCE[x["code"]]
        if (x["source_sha256"]!=sha or str(x["announcement_id"])!=announcement
            or vals!=values or set(vals)!=FIELDS
            or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values())):
            raise ValueError("invalid cumulative value or original")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY",
                         "versions":[{**v,"sources":v["sources"]+[PIN+":"+MEMBER],"value_versions":[vals]}]}
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":ledger["unique_value_issuers"]+len(EXPECTED),
         "balance_total_repair_codes":sorted(EXPECTED),"balance_total_repair_sha256":PIN}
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
    print("P2_BALANCE_TOTAL_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["balance_total_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
