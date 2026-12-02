"""Append one standalone-boundary replay gain; preserve all 56 previous replay values."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_financial_revenue_repair_ledger import EXPECTED as FIRST
from collector.p2_financial_cumulative_period_repair_ledger import EXPECTED as SECOND
from collector.p2_financial_profit_label_repair_ledger import EXPECTED as THIRD
from collector.p2_financial_cash_flow_repair_ledger import EXPECTED as FOURTH
from collector.p2_financial_split_period_repair_ledger import EXPECTED as FIFTH
PRIOR = FIRST | SECOND | THIRD | FOURTH | FIFTH
from collector.p2_gap_disposition import safe

BASE = "e9c66697515ec5ec726395b0865167df0fd19352a064286261a5f76c04c0b220"
DIAG = "e39d5d7bd985812a40cd1b62a9427cb7d15e2cf159fe5ecc148b101cc343ac7c"
SCOPE = "5876f43bf32c79c4a9c2ca3d21fcc22af6650fdfef805c1345c72c0b43203c07"
MEMBER = "p2-financial-revenue-original-context.json"
EXPECTED = {"sz.000001"}


def run(baseline, diagnostic):
    ledger, queue = read(baseline, BASE, ["ledger.json", "queue.json"])
    report, = read(diagnostic, DIAG, [MEMBER])
    for obj in (ledger, queue, report):
        safe(obj)
    if build(ledger) != queue or queue["counts"] != dict(missing_original=75, unattempted=0, parse_pending=83, review=0, values=3036):
        raise ValueError("wrong baseline")
    if set(ledger["revenue_offline_repair_codes"]) != FIRST or set(ledger["cumulative_period_repair_codes"]) != SECOND or set(ledger["profit_label_repair_codes"]) != THIRD or set(ledger["cash_flow_repair_codes"]) != FOURTH or set(ledger["split_period_repair_codes"]) != FIFTH or PRIOR & EXPECTED:
        raise ValueError("wrong prior gain scope")
    records = report["records"]
    if (report["asof"] != ledger["asof"] or report["baseline_sha256"] != SCOPE
        or report["requested"] != 58 or len(records) != 58
        or len({r["code"] for r in records}) != 58
        or dict(Counter(r["status"] for r in records)) != dict(NOW_EXTRACTABLE=57, UNRESOLVED=1)
        or report["counts"] != dict(NOW_EXTRACTABLE=57, UNRESOLVED=1)):
        raise ValueError("wrong diagnostic scope")
    rows = {r["code"]: r for r in ledger["records"]}
    gains, preserved = [], []
    for x in records:
        code = x["code"]
        r = rows[code]
        if len(r["versions"]) != 1:
            raise ValueError("ambiguous original")
        v = r["versions"][0]
        if (v["source_sha256"] != x["source_sha256"] or
            v["announcement_id"] != x["announcement_id"] or x["source"] not in v["sources"]):
            raise ValueError("original mismatch")
        if code in PRIOR:
            if (r["status"] != "VALUES_RESEARCH_ONLY" or x["status"] != "NOW_EXTRACTABLE"
                or v["value_versions"] != [x["values"]]):
                raise ValueError("prior accepted values regressed")
            preserved.append(code)
            continue
        if r["status"] != "PDF_ONLY" or v["value_versions"]:
            raise ValueError("wrong pending issuer")
        if x["status"] != "NOW_EXTRACTABLE":
            continue
        vals = x["values"]
        if set(vals) != FIELDS or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}", n) for n in vals.values()):
            raise ValueError("invalid values")
        rows[code] = {**r, "status": "VALUES_RESEARCH_ONLY",
            "versions": [{**v, "sources": v["sources"] + [DIAG + ":" + MEMBER],
                          "value_versions": [vals]}]}
        gains.append(code)
    if set(preserved) != PRIOR or len(preserved) != 56 or set(gains) != EXPECTED or len(gains) != 1:
        raise ValueError("wrong gain or preservation scope")
    out = {**ledger, "records": [rows[r["code"]] for r in ledger["records"]],
           "unique_value_issuers": 3037, "standalone_boundary_repair_codes": sorted(gains),
           "standalone_boundary_repair_archive_sha256": DIAG}
    q = build(out)
    if q["counts"] != dict(missing_original=75, unattempted=0, parse_pending=82, review=0, values=3037):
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
    print("P2_STANDALONE_BOUNDARY_REPAIR_LEDGER:", json.dumps({"counts": q["counts"], "new_codes": ledger["standalone_boundary_repair_codes"]}))
