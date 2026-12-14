"""Reconcile 11 pinned offline replay gains against the accepted ICBC ledger."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe

BASE="58c42cb87651f2cfd411fb7c475bc501228bea43bdfeadd25872b6bd2a6766e6"
SCOPE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
PIN="1d620684bce6b7ae7bd363b596a33c9c39235b1c88a4cd746fa7fce00df507fa"
MEMBER="p2-financial-remaining-original-replay.json"
EXPECTED={"sh.600016","sh.601166","sh.601169","sh.601336","sh.601916","sh.601939","sh.601988","sz.000333","sz.000822","sz.001227","sz.002142"}

def run(baseline,diagnostic):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(diagnostic,PIN,[MEMBER])
    for obj in (ledger,q,report):safe(obj)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=77,review=0,values=3067):
        raise ValueError("wrong baseline")
    scope={c for b in q["offline_batches"] for c in b["codes"]}
    rows={r["code"]:r for r in ledger["records"]}
    if len(scope)!=77 or scope!={c for c,r in rows.items() if r["status"]=="PDF_ONLY"}:
        raise ValueError("wrong pending scope")
    if any(r["eligible_for_trading"] is not False for r in rows.values()):
        raise ValueError("unsafe ledger")
    records=report["records"]
    counts=dict(NOW_EXTRACTABLE=11,UNRESOLVED=66)
    if (report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=SCOPE
        or report["officially_certified"]!=0 or report["requested"]!=77
        or len(records)!=77 or {r["code"] for r in records}!=scope
        or report["counts"]!=counts or dict(Counter(r["status"] for r in records))!=counts):
        raise ValueError("wrong replay scope")
    gains={r["code"] for r in records if r["status"]=="NOW_EXTRACTABLE"}
    if gains!=EXPECTED:raise ValueError("unexpected gains")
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
        if set(vals)!=FIELDS or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values()):
            raise ValueError("invalid values")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[PIN+":"+MEMBER],"value_versions":[vals]}]}
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":ledger["unique_value_issuers"]+len(gains),
         "remaining_batch_repair_codes":sorted(gains),"remaining_batch_repair_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=66,review=0,values=3078):
        raise ValueError("wrong final partition")
    return out,queue

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_REMAINING_BATCH_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["remaining_batch_repair_codes"]}))
