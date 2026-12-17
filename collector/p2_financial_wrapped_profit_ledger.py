"""Admit five pinned wrapped-profit originals without recounting fifteen prior gains."""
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

BASE="587a510bda73ee05c90d5dce849215d9471f2fb0096c5803ea2027f88bce12ab"
PIN="25570af1294e996ebda2215cfb7454657ebd2a629aa074d261070c6ec95b1325"
MEMBER="p2-financial-remaining-original-replay.json"
EVIDENCE={
    "sh.603055": [
        "e857adf9d4754d3b1fb2c7f803739e31c92bd1cf85d8f8e60d45c08ddf3b8448",
        "1225647032",
        {
            "revenue": "5139513065.65",
            "prior_revenue": "4703065597.09",
            "net_profit": "512662566.72",
            "prior_net_profit": "428263855.76",
            "operating_cash_flow": "1239189408.91",
            "assets": "12294392248.57",
            "liabilities": "6560653689.62"
        }
    ],
    "sh.603062": [
        "4dd9641c6f2ddb77ec54801b0c41d7d3e1b4e588241cfb8048c95ee1f5ea8410",
        "1225623817",
        {
            "revenue": "1333774486.76",
            "prior_revenue": "1348709920.73",
            "net_profit": "73136634.05",
            "prior_net_profit": "165396797.32",
            "operating_cash_flow": "-43552750.38",
            "assets": "3057538797.42",
            "liabilities": "1027068458.32"
        }
    ],
    "sh.603879": [
        "3a5fc68c5e27890e841e5a764468bd220bc9fb202a3aa8ce579aad7d021463a9",
        "1225650605",
        {
            "revenue": "273765189.24",
            "prior_revenue": "230744151.77",
            "net_profit": "-21806126.59",
            "prior_net_profit": "-9263707.73",
            "operating_cash_flow": "-28443576.23",
            "assets": "275905524.98",
            "liabilities": "46337342.93"
        }
    ],
    "sz.000757": [
        "2faf032b1b430f9eeac26e0788372aeefeca5c446298e92d4618f4d9055dea2f",
        "1225631868",
        {
            "revenue": "1514831104.48",
            "prior_revenue": "2183052731.90",
            "net_profit": "30093927.10",
            "prior_net_profit": "42775218.68",
            "operating_cash_flow": "197983879.89",
            "assets": "2500129982.03",
            "liabilities": "884579925.19"
        }
    ],
    "sz.002176": [
        "c7c629965e74df48029606183f95711318d0b56d4c599ef87a455d0c2ac3f330",
        "1225640713",
        {
            "revenue": "1457376596.58",
            "prior_revenue": "1432138975.03",
            "net_profit": "-288191646.03",
            "prior_net_profit": "-115270416.00",
            "operating_cash_flow": "45703985.85",
            "assets": "5519601068.54",
            "liabilities": "2630835151.39"
        }
    ]
}
EXPECTED=set(EVIDENCE)
PRIOR={**split.PRIOR,**{c:(*v,split.PIN) for c,v in split.EVIDENCE.items()}}
PREVIOUS=set(PRIOR)
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=50,review=0,values=3094)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=45,review=0,values=3099)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(bocom.EXPECTED) or ledger["bocom_repair_sha256"]!=bocom.PIN
        or ledger["liability_wrap_repair_codes"]!=sorted(wrap.EXPECTED) or ledger["liability_wrap_repair_sha256"]!=wrap.PIN
        or ledger["bank_revenue_scope_repair_codes"]!=sorted(revenue.EXPECTED) or ledger["bank_revenue_scope_repair_sha256"]!=revenue.PIN
        or ledger["bank_profit_cash_scope_repair_codes"]!=sorted(bank.EXPECTED) or ledger["bank_profit_cash_scope_repair_sha256"]!=bank.PIN
        or ledger["balance_total_repair_codes"]!=sorted(balance.EXPECTED) or ledger["balance_total_repair_sha256"]!=balance.PIN
        or ledger["split_profit_repair_codes"]!=sorted(split.EXPECTED) or ledger["split_profit_repair_sha256"]!=split.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=50 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=20,UNRESOLVED=45)
    # The replay used the earlier pinned 65-issuer scope. All fifteen prior gains
    # must match their already admitted values and original evidence exactly.
    if (len(PREVIOUS)!=15 or len(EXPECTED)!=5 or EXPECTED&PREVIOUS or not EXPECTED<=scope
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
         "wrapped_profit_repair_codes":sorted(EXPECTED),"wrapped_profit_repair_sha256":PIN}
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
    print("P2_WRAPPED_PROFIT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["wrapped_profit_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
