"""Append pinned revenue replay gains without changing prior accepted values."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_gap_disposition import safe

BASE = "7e90a172b521a5acc5e1efcfbda3e72282f93bbd70d1b6c0c4af661a5a121a89"
DIAG = "2983d701a28ab18b7dfdf8e35feb477f90919e221da87b6aa2b62c742a815878"
SCOPE = "5876f43bf32c79c4a9c2ca3d21fcc22af6650fdfef805c1345c72c0b43203c07"
MEMBER = "p2-financial-revenue-original-context.json"
EXPECTED = set("sh.600030 sh.600109 sh.600155 sh.600369 sh.600621 sh.600816 sh.600906 sh.600909 sh.600918 sh.600927 sh.600958 sh.600999 sh.601066 sh.601077 sh.601099 sh.601108 sh.601136 sh.601162 sh.601211 sh.601236 sh.601375 sh.601377 sh.601456 sh.601555 sh.601601 sh.601665 sh.601688 sh.601696 sh.601878 sh.601881 sh.601901 sh.601990 sh.601995 sh.603093 sz.000987 sz.002736".split())


def run(baseline, diagnostic):
    ledger, queue = read(baseline, BASE, ["ledger.json", "queue.json"])
    report, = read(diagnostic, DIAG, [MEMBER])
    for obj in (ledger, queue, report):
        safe(obj)
    if build(ledger) != queue or queue["counts"] != dict(missing_original=75, unattempted=0, parse_pending=139, review=0, values=2980):
        raise ValueError("wrong baseline")
    records = report["records"]
    if (report["asof"] != ledger["asof"] or report["baseline_sha256"] != SCOPE
        or report["requested"] != 58 or len(records) != 58
        or len({r["code"] for r in records}) != 58
        or dict(Counter(r["status"] for r in records)) != dict(NOW_EXTRACTABLE=36, UNRESOLVED=22)
        or report["counts"] != dict(NOW_EXTRACTABLE=36, UNRESOLVED=22)):
        raise ValueError("wrong diagnostic scope")
    rows = {r["code"]: r for r in ledger["records"]}
    gains = []
    for x in records:
        r = rows[x["code"]]
        if r["status"] != "PDF_ONLY" or len(r["versions"]) != 1:
            raise ValueError("wrong pending issuer")
        v = r["versions"][0]
        if (v["source_sha256"] != x["source_sha256"] or
            v["announcement_id"] != x["announcement_id"] or
            x["source"] not in v["sources"] or v["value_versions"]):
            raise ValueError("original mismatch")
        if x["status"] != "NOW_EXTRACTABLE":
            continue
        vals = x["values"]
        if set(vals) != FIELDS or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}", n) for n in vals.values()):
            raise ValueError("invalid values")
        rows[x["code"]] = {**r, "status": "VALUES_RESEARCH_ONLY",
            "versions": [{**v, "sources": v["sources"] + [DIAG + ":" + MEMBER],
                          "value_versions": [vals]}]}
        gains.append(x["code"])
    if set(gains) != EXPECTED or len(gains) != 36:
        raise ValueError("unexpected gains")
    out = {**ledger, "records": [rows[r["code"]] for r in ledger["records"]],
           "unique_value_issuers": 3016, "revenue_offline_repair_codes": sorted(gains),
           "revenue_offline_repair_archive_sha256": DIAG}
    q = build(out)
    if q["counts"] != dict(missing_original=75, unattempted=0, parse_pending=103, review=0, values=3016):
        raise ValueError("wrong final partition")
    return out, q


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("baseline", "diagnostic", "out"):
        p.add_argument("--" + n, type=Path, required=True)
    a = p.parse_args()
    ledger, q = run(a.baseline, a.diagnostic)
    a.out.mkdir(parents=True, exist_ok=False)
    for n, obj in (("ledger", ledger), ("queue", q)):
        (a.out / (n + ".json")).write_text(json.dumps(obj, indent=2))
    print("P2_FINANCIAL_REVENUE_REPAIR_LEDGER:", json.dumps({"counts": q["counts"], "new_codes": ledger["revenue_offline_repair_codes"]}))
