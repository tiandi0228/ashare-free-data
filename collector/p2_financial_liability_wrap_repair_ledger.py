"""Admit one verified original from the two-gain replay without recounting BOCOM."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe
from collector import p2_financial_bocom_repair_ledger as bocom

BASE="082545e0a85ac6c417e24d226942e4c5ce59bd019b8458e44e88b8ecb75a7114"
PIN="8993f374531017fca10ed3eec05748d6295615741bb165ed4597c45555a83fff"
MEMBER="p2-financial-remaining-original-replay.json"
EXPECTED={"sh.600874"}
PREVIOUS=bocom.EXPECTED
SOURCE_SHA="968b06746881250a34c6f77ba77174a024170ebcdcc12f4cf047a4407f50ee4e"
ANNOUNCEMENT="1225620844"
VALUES=dict(revenue="3447194750.96",prior_revenue="3447113721.85",
            net_profit="756374278.73",prior_net_profit="740622152.62",
            operating_cash_flow="1762202261.94",assets="25608686334.27",
            liabilities="13766409248.56")
BEFORE=dict(missing_original=50,unattempted=0,parse_pending=64,review=0,values=3080)
AFTER=dict(missing_original=50,unattempted=0,parse_pending=63,review=0,values=3081)

def accept(ledger,q,report):
    for obj in (ledger,q,report):safe(obj)
    if (build(ledger)!=q or q["counts"]!=BEFORE or ledger["asof"]!="2026-11-25"
        or ledger["bocom_repair_codes"]!=sorted(PREVIOUS) or ledger["bocom_repair_sha256"]!=bocom.PIN):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=64 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"} or scope&PREVIOUS:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=2,UNRESOLVED=63)
    # The replay used the immediately preceding baseline. BOCOM is
    # already admitted; require exact agreement rather than admitting it again.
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
            if (r["status"]!="VALUES_RESEARCH_ONLY" or v["value_versions"]!=[bocom.VALUES]
                or x["values"]!=bocom.VALUES or x["source_sha256"]!=bocom.SOURCE_SHA
                or str(x["announcement_id"])!=bocom.ANNOUNCEMENT
                or bocom.PIN+":"+MEMBER not in v["sources"]):
                raise ValueError("prior BOCOM evidence changed")
            continue
        if r["status"]!="PDF_ONLY" or v["value_versions"]:
            raise ValueError("wrong pending issuer")
        if x["code"] not in EXPECTED:continue
        vals=x["values"]
        if (x["source_sha256"]!=SOURCE_SHA or str(x["announcement_id"])!=ANNOUNCEMENT
            or vals!=VALUES or set(vals)!=FIELDS
            or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values())):
            raise ValueError("invalid liability wrap values or original")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY",
                         "versions":[{**v,"sources":v["sources"]+[PIN+":"+MEMBER],"value_versions":[vals]}]}
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":ledger["unique_value_issuers"]+len(EXPECTED),
         "liability_wrap_repair_codes":sorted(EXPECTED),"liability_wrap_repair_sha256":PIN}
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
    print("P2_LIABILITY_WRAP_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["liability_wrap_repair_codes"],"trade_gate":l["trade_gate"],"orders":l["orders"],"historical_PIT_verified":l["historical_PIT_verified"]}))
