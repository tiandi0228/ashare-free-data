"""Admit three verified cumulative financial originals without recounting two previous gains."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
from collector import p2_financial_bocom_repair_ledger as bocom
from collector import p2_financial_liability_wrap_repair_ledger as wrap

BASE="00e21c29260dd951bddbd5fa2a7f28e599ac8b45e8796d279284f7affd121b5d"
PIN="7ff1166187c65b5a6e7733da2abe395bef49bab70b8cac3b51ace3a7ad965ee0"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.601319": [
        "5340ff0907159c083dc6212a2df54fabfc02dddbec1ee61e3b93881ee13d44a8",
        "1225648849",
        {
            "revenue": "511995000000.00",
            "prior_revenue": "520990000000.00",
            "net_profit": "42838000000.00",
            "prior_net_profit": "63401000000.00",
            "operating_cash_flow": "98608000000.00",
            "assets": "2173515000000.00",
            "liabilities": "1708726000000.00"
        }
    ],
    "sz.002839": [
        "425289b61301575da020181558b6f1c6437dfdbb4197dcb7bf23d298557aecd1",
        "1225644006",
        {
            "revenue": "3472576261.54",
            "prior_revenue": "3675518339.46",
            "net_profit": "1611693399.44",
            "prior_net_profit": "1580438056.16",
            "operating_cash_flow": "713346981.92",
            "assets": "235775241002.80",
            "liabilities": "215860460482.07"
        }
    ],
    "sz.002936": [
        "2707d1d14feee2fafbb4df19b4566104506825b26cbe237c19646e403ad54974",
        "1225636311",
        {
            "revenue": "9700876000.00",
            "prior_revenue": "9394732000.00",
            "net_profit": "2427112000.00",
            "prior_net_profit": "2300027000.00",
            "operating_cash_flow": "13705596000.00",
            "assets": "782911881000.00",
            "liabilities": "723394685000.00"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={"sh.601328":(bocom.SOURCE_SHA,bocom.ANNOUNCEMENT,bocom.VALUES,bocom.PIN),
       "sh.600874":(wrap.SOURCE_SHA,wrap.ANNOUNCEMENT,wrap.VALUES,wrap.PIN)}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=63,review=0,values=3081)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=60,review=0,values=3084)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=63 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=5,UNRESOLVED=60)
    # The replay used the earlier pinned 65-issuer scope. Both prior gains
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
         "bank_revenue_scope_repair_codes":sorted(EXPECTED),"bank_revenue_scope_repair_sha256":PIN}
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
    print("P2_BANK_REVENUE_SCOPE_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["bank_revenue_scope_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
