"""Admit two pinned bank continuation originals without recounting twenty prior gains."""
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

BASE="51999ed99446c44528ae10e2dcebf132290d39f4416b4210fb865983b6e5c04a"
PIN="5826d4a44ecb0d0d48de8f3d77a7c5e16d7bbf4251cfed2e11d422aa681144de"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.601825": [
        "30455f38e446176ad041f9171754069f54f8fd7ed5cea44cf040858d2be04599",
        "1225649417",
        {
            "revenue": "20241949000.00",
            "prior_revenue": "19831464000.00",
            "net_profit": "10933362000.00",
            "prior_net_profit": "10813748000.00",
            "operating_cash_flow": "38857102000.00",
            "assets": "1687072959000.00",
            "liabilities": "1549339701000.00"
        }
    ],
    "sh.601998": [
        "a36f87ca9aaff8b640a2eab1a900e42a7fbb08eba2a7e9015eb7f9891b53170f",
        "1225645558",
        {
            "revenue": "162641000000.00",
            "prior_revenue": "157403000000.00",
            "net_profit": "56157000000.00",
            "prior_net_profit": "54267000000.00",
            "operating_cash_flow": "303395000000.00",
            "assets": "10378998000000.00",
            "liabilities": "9476594000000.00"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**wrapped.PRIOR,**{c:(*v,wrapped.PIN) for c,v in wrapped.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=45,review=0,values=3099)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=43,review=0,values=3101)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN
        or ledger["bank_profit_cash_scope_repair_codes"]!=sorted(bank.EXPECTED) or ledger["bank_profit_cash_scope_repair_sha256"]!=bank.PIN
        or ledger["balance_total_repair_codes"]!=sorted(balance.EXPECTED) or ledger["balance_total_repair_sha256"]!=balance.PIN
        or ledger["split_profit_repair_codes"]!=sorted(split.EXPECTED) or ledger["split_profit_repair_sha256"]!=split.PIN
        or ledger["wrapped_profit_repair_codes"]!=sorted(wrapped.EXPECTED) or ledger["wrapped_profit_repair_sha256"]!=wrapped.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=45 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=22,UNRESOLVED=43)
    # The replay used the earlier pinned 65-issuer scope. All twenty prior gains
    # must match their already admitted values and original evidence exactly.
    if (len(PREVIOUS)!=20 or len(EXPECTED)!=2 or EXPECTED&PREVIOUS or not EXPECTED<=scope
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
         "bank_profit_continuation_codes":sorted(EXPECTED),"bank_profit_continuation_sha256":PIN}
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
    print("P2_BANK_PROFIT_CONTINUATION_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["bank_profit_continuation_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
