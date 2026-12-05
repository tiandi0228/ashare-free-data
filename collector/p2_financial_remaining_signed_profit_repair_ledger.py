"""Admit two signed-profit gains, preserving both prior remaining-scope gains."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe

BASE = "17455a68f743b266e1a221e1955f276468dacf9ab49490f88daa94edde65aef7"
SCOPE = "135441ec7f9a29c8c5c39dbe7ca2ce386ada1abc46479e5441f7cd6bf166b06a"
DIAG = "7e502f33bacb041ed0fb48a0172baec444673e6625bce061be8284873d02275a"
MEMBER = "p2-financial-remaining-original-replay.json"
EXPECTED = {"sh.600926","sz.000898"}
PRIOR = {"sz.000686","sz.002958"}

def run(baseline, diagnostic):
    ledger, queue = read(baseline, BASE, ["ledger.json", "queue.json"])
    report, = read(diagnostic, DIAG, [MEMBER])
    for obj in (ledger, queue, report):
        safe(obj)
    if build(ledger) != queue or queue["counts"] != dict(missing_original=75, unattempted=0, parse_pending=79, review=0, values=3040):
        raise ValueError("wrong baseline")
    if set(ledger["remaining_unit_repair_codes"])|set(ledger["remaining_period_repair_codes"])!=PRIOR:
        raise ValueError("wrong previous gains")
    scope = {c for batch in queue["offline_batches"] for c in batch["codes"]} | PRIOR
    records = report["records"]
    if (len(scope)!=81 or report["asof"]!=ledger["asof"] or report["baseline_sha256"]!=SCOPE
        or report["requested"]!=81 or len(records)!=81 or {r["code"] for r in records}!=scope
        or dict(Counter(r["status"] for r in records))!=dict(NOW_EXTRACTABLE=4, UNRESOLVED=77)
        or report["counts"]!=dict(NOW_EXTRACTABLE=4, UNRESOLVED=77)):
        raise ValueError("wrong replay scope")
    rows = {r["code"]: r for r in ledger["records"]}
    gains=[]
    for x in records:
        r=rows[x["code"]]
        if x["code"] in PRIOR:
            if r["status"]!="VALUES_RESEARCH_ONLY" or len(r["versions"])!=1 or x["status"]!="NOW_EXTRACTABLE":
                raise ValueError("prior gain regressed")
            v=r["versions"][0]
            if v["value_versions"]!=[x["values"]] or v["source_sha256"]!=x["source_sha256"] or v["announcement_id"]!=x["announcement_id"] or x["source"] not in v["sources"]:
                raise ValueError("prior gain changed")
            continue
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
    if set(gains)!=EXPECTED or len(gains)!=2:
        raise ValueError("unexpected gain")
    out={**ledger,"records":[rows[r["code"]] for r in ledger["records"]],
         "unique_value_issuers":3042,"remaining_signed_profit_repair_codes":sorted(gains),"remaining_signed_profit_repair_archive_sha256":DIAG}
    q=build(out)
    if q["counts"]!=dict(missing_original=75, unattempted=0, parse_pending=77, review=0, values=3042):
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
    print("P2_REMAINING_SIGNED_PROFIT_REPAIR_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":ledger["remaining_signed_profit_repair_codes"]}))
