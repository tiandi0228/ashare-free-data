"""Append five profit-label replay gains; preserve all 49 previous replay values."""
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
PRIOR = FIRST | SECOND
from collector.p2_gap_disposition import safe

BASE = "ec4432f62caf0b07c0d3c0cc04bd5c956ecdb1da982544e6d8a46892585668b8"
DIAG = "f91c6f29106abfa48620458c8628609edddf06b3435c75dde927515bb1c00839"
SCOPE = "5876f43bf32c79c4a9c2ca3d21fcc22af6650fdfef805c1345c72c0b43203c07"
MEMBER = "p2-financial-revenue-original-context.json"
EXPECTED = set("sh.600901 sh.600908 sh.601128 sh.601577 sh.603323".split())


def run(baseline, diagnostic):
    ledger, queue = read(baseline, BASE, ["ledger.json", "queue.json"])
    report, = read(diagnostic, DIAG, [MEMBER])
    for obj in (ledger, queue, report):
        safe(obj)
    if build(ledger) != queue or queue["counts"] != dict(missing_original=75, unattempted=0, parse_pending=90, review=0, values=3029):
        raise ValueError("wrong baseline")
    if set(ledger["revenue_offline_repair_codes"]) != FIRST or set(ledger["cumulative_period_repair_codes"]) != SECOND or PRIOR & EXPECTED:
        raise ValueError("wrong prior gain scope")
    records = report["records"]
    if (report["asof"] != ledger["asof"] or report["baseline_sha256"] != SCOPE
        or report["requested"] != 58 or len(records) != 58
        or len({r["code"] for r in records}) != 58
        or dict(Counter(r["status"] for r in records)) != dict(NOW_EXTRACTABLE=54, UNRESOLVED=4)
        or report["counts"] != dict(NOW_EXTRACTABLE=54, UNRESOLVED=4)):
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
    if set(preserved) != PRIOR or len(preserved) != 49 or set(gains) != EXPECTED or len(gains) != 5:
        raise ValueError("wrong gain or preservation scope")
    out = {**ledger, "records": [rows[r["code"]] for r in ledger["records"]],
           "unique_value_issuers": 3034, "profit_label_repair_codes": sorted(gains),
           "profit_label_repair_archive_sha256": DIAG}
    q = build(out)
    if q["counts"] != dict(missing_original=75, unattempted=0, parse_pending=85, review=0, values=3034):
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
    print("P2_PROFIT_LABEL_REPAIR_LEDGER:", json.dumps({"counts": q["counts"], "new_codes": ledger["profit_label_repair_codes"]}))
