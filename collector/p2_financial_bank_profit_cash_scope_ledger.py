"""Admit two pinned bank statement originals without recounting five previous gains."""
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

BASE="024389ec1f9242f4a929cc531e0d6e7160c1330800c59082af4ef82fe3fe6b92"
PIN="a1ffae3a1fa4bc79332874cd56330fa96c962e5907f54847db0143b44130832b"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.601288": [
        "c390d2878728119cdc75cc39784404e740b843534f72c6aafb22184f79c4e2c9",
        "1225649460",
        {
            "revenue": "618812000000.00",
            "prior_revenue": "550876000000.00",
            "net_profit": "237450000000.00",
            "prior_net_profit": "222323000000.00",
            "operating_cash_flow": "810595000000.00",
            "assets": "52124798000000.00",
            "liabilities": "48731438000000.00"
        }
    ],
    "sz.002807": [
        "8ceff08e1c5f15b98b245b23377579af25fc679a3a784323c55f63f3d5ce56f1",
        "1225630903",
        {
            "revenue": "3381031000.00",
            "prior_revenue": "3203813000.00",
            "net_profit": "1306193000.00",
            "prior_net_profit": "1257893000.00",
            "operating_cash_flow": "10639489000.00",
            "assets": "230817935000.00",
            "liabilities": "209872282000.00"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**revenue.PRIOR,**{c:(*v,revenue.PIN) for c,v in revenue.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=60,review=0,values=3084)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=58,review=0,values=3086)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=60 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=7,UNRESOLVED=58)
    # The replay used the earlier pinned 65-issuer scope. All five prior gains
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
         "bank_profit_cash_scope_repair_codes":sorted(EXPECTED),"bank_profit_cash_scope_repair_sha256":PIN}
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
    print("P2_BANK_PROFIT_CASH_SCOPE_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["bank_profit_cash_scope_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
