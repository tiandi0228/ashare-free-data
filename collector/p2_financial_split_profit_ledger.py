"""Admit three pinned split-profit originals without recounting twelve prior gains."""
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

BASE="0604a690975f5a93e650d53ff882a67a48a0ec0a3ae30e27cd43a1193246bdd0"
PIN="82850f933454dab52cba81570707a2553cb8a4c2599f02b94bf91fa5449c064b"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.600029": [
        "8008b159eacaff7aa93fdf51da911e3d009d7bb8f77f4ae78fa191f3828a7d4d",
        "1225650138",
        {
            "revenue": "147212000000.00",
            "prior_revenue": "137665000000.00",
            "net_profit": "-3357000000.00",
            "prior_net_profit": "3996000000.00",
            "operating_cash_flow": "25063000000.00",
            "assets": "370549000000.00",
            "liabilities": "319624000000.00"
        }
    ],
    "sh.600217": [
        "62f42c01bccdf51aa4c4e36101dfcf8f4610bea5ccb6fcfc0534a684b46ec76a",
        "1225642697",
        {
            "revenue": "2218846394.19",
            "prior_revenue": "2448695793.90",
            "net_profit": "-56535715.31",
            "prior_net_profit": "-377644335.26",
            "operating_cash_flow": "768600239.35",
            "assets": "4825047796.26",
            "liabilities": "2005231963.12"
        }
    ],
    "sh.601798": [
        "6fff7e0170192c58526e96124af9c1e073b9790bd35b3acf352f1c96bc45bc28",
        "1225634521",
        {
            "revenue": "1103057079.46",
            "prior_revenue": "985513827.88",
            "net_profit": "77010339.41",
            "prior_net_profit": "50119170.62",
            "operating_cash_flow": "-211108660.24",
            "assets": "3406075769.86",
            "liabilities": "2019942255.34"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**balance.PRIOR,**{c:(*v,balance.PIN) for c,v in balance.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=53,review=0,values=3091)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=50,review=0,values=3094)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN
        or ledger["bank_profit_cash_scope_repair_codes"]!=sorted(bank.EXPECTED) or ledger["bank_profit_cash_scope_repair_sha256"]!=bank.PIN
        or ledger["balance_total_repair_codes"]!=sorted(balance.EXPECTED) or ledger["balance_total_repair_sha256"]!=balance.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=53 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=15,UNRESOLVED=50)
    # The replay used the earlier pinned 65-issuer scope. All twelve prior gains
    # must match their already admitted values and original evidence exactly.
    if (len(PREVIOUS)!=12 or len(EXPECTED)!=3 or EXPECTED&PREVIOUS or not EXPECTED<=scope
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
         "split_profit_repair_codes":sorted(EXPECTED),"split_profit_repair_sha256":PIN}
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
    print("P2_SPLIT_PROFIT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["split_profit_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
