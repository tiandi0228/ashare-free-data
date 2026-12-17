"""Admit four pinned cash-flow originals without recounting twenty-two prior gains."""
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

BASE="4e6bcb80b4532be9a265f2cb11cef1f52d7cd66feacbf94a7f6c22949efbcb4f"
PIN="b3690ef1f1a2c807001ac02214ce6918c5860b3d6932ae5c7d1a15e5982584d0"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.601618": [
        "660611f2068b4119967942e2b2036282e848ac1cdee572d8baa787b5432d9b9e",
        "1225647955",
        {
            "revenue": "252826651000.00",
            "prior_revenue": "335093765000.00",
            "net_profit": "4441919000.00",
            "prior_net_profit": "5388364000.00",
            "operating_cash_flow": "-19866399000.00",
            "assets": "787258287000.00",
            "liabilities": "597421713000.00"
        }
    ],
    "sh.601668": [
        "9295da8f3611c7464b72fb09e36f604aa9e8762788b0287702d727c6390d04dd",
        "1225650391",
        {
            "revenue": "1335711672000.00",
            "prior_revenue": "1558355844000.00",
            "net_profit": "37789317000.00",
            "prior_net_profit": "49348048000.00",
            "operating_cash_flow": "-45393152000.00",
            "assets": "3709298693000.00",
            "liabilities": "2858134936000.00"
        }
    ],
    "sz.000002": [
        "f12a3dd83256c9ac6225ef16c650f697a00791c1820d1486ff9738d6d2ef697b",
        "1225644984",
        {
            "revenue": "104998998452.20",
            "prior_revenue": "161388415447.04",
            "net_profit": "-25750583226.59",
            "prior_net_profit": "-28236658916.01",
            "operating_cash_flow": "-2222350971.84",
            "assets": "932801148170.73",
            "liabilities": "727233438236.09"
        }
    ],
    "sz.000750": [
        "9e6899927005678c0ed620ef37fe7e7f5fa7caf6da4329f564b80255d686b079",
        "1225645001",
        {
            "revenue": "2874124690.45",
            "prior_revenue": "2616666971.50",
            "net_profit": "666339206.20",
            "prior_net_profit": "767447403.11",
            "operating_cash_flow": "10132160382.18",
            "assets": "81286976419.23",
            "liabilities": "57328450334.38"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**continuation.PRIOR,**{c:(*v,continuation.PIN) for c,v in continuation.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=43,review=0,values=3101)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=39,review=0,values=3105)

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
        or ledger["bank_profit_continuation_codes"]!=sorted(continuation.EXPECTED) or ledger["bank_profit_continuation_sha256"]!=continuation.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=43 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=26,UNRESOLVED=39)
    # The replay used the earlier pinned 65-issuer scope. All twenty-two prior gains
    # must match their already admitted values and original evidence exactly.
    if (len(PREVIOUS)!=22 or len(EXPECTED)!=4 or EXPECTED&PREVIOUS or not EXPECTED<=scope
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
         "cash_flow_reconciliation_codes":sorted(EXPECTED),"cash_flow_reconciliation_sha256":PIN}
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
    print("P2_CASH_FLOW_RECONCILIATION_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["cash_flow_reconciliation_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
