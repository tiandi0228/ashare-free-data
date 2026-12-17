"""Admit five pinned revenue/unit originals without recounting twenty-six prior gains."""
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
from collector import p2_financial_balance_total_ledger as balance
from collector import p2_financial_split_profit_ledger as split
from collector import p2_financial_wrapped_profit_ledger as wrapped
from collector import p2_financial_bank_profit_continuation_ledger as continuation
from collector import p2_financial_cash_flow_reconciliation_ledger as cash_reconciliation

BASE="d5dda950c2d5f488ebec3e5728b4bd0439d3cd4e551f45c57dc90a7e049958e4"
PIN="8c6a11aff93fc99434e83e56089e02aeaf19ddd1cf9cb4049aadd3375286403c"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.600928": [
        "a846ac95a639a5584f9d4f41c2bd8de24613bac6b3064f7984012e241c617d6d",
        "1225644376",
        {
            "revenue": "8436475000.00",
            "prior_revenue": "7690989000.00",
            "net_profit": "2187691000.00",
            "prior_net_profit": "2030791000.00",
            "operating_cash_flow": "36914896000.00",
            "assets": "554418815000.00",
            "liabilities": "512035752000.00"
        }
    ],
    "sh.601658": [
        "1a56186a0fcf0bed7a74bc02cb4bd2f323c867a0c3ffe2f41e44bd6b8917e173",
        "1225648317",
        {
            "revenue": "281610000000.00",
            "prior_revenue": "265080000000.00",
            "net_profit": "80208000000.00",
            "prior_net_profit": "76794000000.00",
            "operating_cash_flow": "335188000000.00",
            "assets": "19851316000000.00",
            "liabilities": "18625192000000.00"
        }
    ],
    "sh.601963": [
        "73d5e28864bbebe1335f335a715c526a4acc1a5e71b4d6c2106642b9442681f1",
        "1225636180",
        {
            "revenue": "12985867000.00",
            "prior_revenue": "11740161000.00",
            "net_profit": "5800023000.00",
            "prior_net_profit": "5195833000.00",
            "operating_cash_flow": "29249009000.00",
            "assets": "1126558264000.00",
            "liabilities": "1053588683000.00"
        }
    ],
    "sh.603207": [
        "071c5a8608445793b2205877415986b443800e58c1d8b4070c34e62f519822be",
        "1225620117",
        {
            "revenue": "425897267.01",
            "prior_revenue": "397218590.16",
            "net_profit": "155552736.34",
            "prior_net_profit": "169893968.80",
            "operating_cash_flow": "172006900.87",
            "assets": "1306525992.91",
            "liabilities": "173633016.29"
        }
    ],
    "sz.000153": [
        "e03bd5b9eaaed41844e5b2af21320e2904a929f78f6958b15a2631d61acbcc00",
        "1225633649",
        {
            "revenue": "2423613936.21",
            "prior_revenue": "3125145826.83",
            "net_profit": "84225812.94",
            "prior_net_profit": "98215098.62",
            "operating_cash_flow": "143232215.69",
            "assets": "4971579391.49",
            "liabilities": "2758238458.39"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**cash_reconciliation.PRIOR,**{c:(*v,cash_reconciliation.PIN) for c,v in cash_reconciliation.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=39,review=0,values=3105)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=34,review=0,values=3110)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN
        or ledger["bank_profit_cash_scope_repair_codes"]!=sorted(bank.EXPECTED) or ledger["bank_profit_cash_scope_repair_sha256"]!=bank.PIN
        or ledger["balance_total_repair_codes"]!=sorted(balance.EXPECTED) or ledger["balance_total_repair_sha256"]!=balance.PIN
        or ledger["split_profit_repair_codes"]!=sorted(split.EXPECTED) or ledger["split_profit_repair_sha256"]!=split.PIN
        or ledger["wrapped_profit_repair_codes"]!=sorted(wrapped.EXPECTED) or ledger["wrapped_profit_repair_sha256"]!=wrapped.PIN
        or ledger["bank_profit_continuation_codes"]!=sorted(continuation.EXPECTED) or ledger["bank_profit_continuation_sha256"]!=continuation.PIN
        or ledger["cash_flow_reconciliation_codes"]!=sorted(cash_reconciliation.EXPECTED) or ledger["cash_flow_reconciliation_sha256"]!=cash_reconciliation.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=39 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=31,UNRESOLVED=34)
    # The replay used the earlier pinned 65-issuer scope. All twenty-six prior gains
    # must match their already admitted values and original evidence exactly.
    if (len(PREVIOUS)!=26 or len(EXPECTED)!=5 or EXPECTED&PREVIOUS or not EXPECTED<=scope
        or report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=bocom.BASE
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
         "revenue_unit_boundary_codes":sorted(EXPECTED),"revenue_unit_boundary_sha256":PIN}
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
    print("P2_REVENUE_UNIT_BOUNDARY_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["revenue_unit_boundary_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
