"""Admit only pinned, verified gains from the 81-issuer offline replay."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe

BASE = "135441ec7f9a29c8c5c39dbe7ca2ce386ada1abc46479e5441f7cd6bf166b06a"
DIAG = "1a5c1725d9fe2896c86e8ea3c361970b325945204f97644c3e65f270b1e8ae6e"
MEMBER = "p2-financial-remaining-original-replay.json"
EXPECTED = {"sz.000686"}

def run(baseline, diagnostic):
    ledger, queue = read(baseline, BASE, ["ledger.json", "queue.json"])
    report, = read(diagnostic, DIAG, [MEMBER])
    for obj in (ledger, queue, report):
        safe(obj)
    if build(ledger) != queue or queue["counts"] != dict(missing_original=75, unattempted=0, parse_pending=81, review=0, values=3038):
        raise ValueError("wrong baseline")
    scope = {c for batch in queue["offline_batches"] for c in batch["codes"]}
    records = report["records"]
    if (len(scope)!=81 or report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=BASE
        or report["requested"]!=81 or len(records)!=81 or {r["code"] for r in records}!=scope
        or dict(Counter(r["status"] for r in records))!=dict(NOW_EXTRACTABLE=1, UNRESOLVED=80)
        or report["counts"]!=dict(NOW_EXTRACTABLE=1, UNRESOLVED=80)):
        raise ValueError("wrong replay scope")
    rows = {r["code"]: r for r in ledger["records"]}
    gains=[]
    for x in records:
        r=rows[x["code"]]
        if r["status"]!="PDF_ONLY" or len(r["versions"])!=1:
            raise ValueError("wrong pending issuer")
        v=r["versions"][0]
        if v["value_versions"] or v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]:
            raise ValueError("original mismatch")
        if x["status"]!="NOW_EXTRACTABLE":
            continue
        vals=x["values"]
        if set(vals)!=FIELDS or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values()):
            raise ValueError("invalid values")
        rows[x["code"]]={**r,"status":"VALUES_RESEARCH_ONLY","versions":[{**v,"sources":v["sources"]+[DIAG+":"+MEMBER],"value_versions":[vals]}]}
        gains.append(x["code"])
    if set(gains)!=EXPECTED or len(gains)!=1:
        raise ValueError("unexpected gain")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":3039,"remaining_unit_repair_codes":sorted(gains),"remaining_unit_repair_archive_sha256":DIAG}
    q=build(out)
    if q["counts"]!=dict(missing_original=75, unattempted=0, parse_pending=80, review=0, values=3039):
        raise ValueError("wrong final partition")
    return out,q

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","diagnostic","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    ledger,q=run(a.baseline,a.diagnostic)
    a.out.mkdir(parents=True,exist_ok=False)
    for n,obj in (("ledger",ledger),("queue",q)):
        (a.out/(n+".json")).write_text(json.dumps(obj,indent=2))
    print("P2_REMAINING_UNIT_REPAIR_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":ledger["remaining_unit_repair_codes"]}))
