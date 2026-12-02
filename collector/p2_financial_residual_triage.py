"""Read-only residual financial gap classification; never promotes values."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe


def classify(ledger, diagnostics):
    queue = build(ledger)
    pending = {c for b in queue["offline_batches"] for c in b["codes"]}
    rows = {r["code"]: r for r in ledger["records"]}
    evidence = {c: [] for c in pending}
    for report in diagnostics:
        safe(report)
        if report["asof"] != ledger["asof"]:
            raise ValueError("diagnostic epoch mismatch")
        seen = set()
        for rec in report["records"]:
            code = rec["code"]
            if code in seen:
                raise ValueError("duplicate diagnostic issuer")
            seen.add(code)
            if code not in pending:
                continue
            versions = rows[code]["versions"]
            if len(versions) != 1:
                raise ValueError("ambiguous original")
            version = versions[0]
            if rec.get("source_sha256") != version["source_sha256"]:
                raise ValueError("diagnostic original mismatch")
            evidence[code].append({
                "status": rec.get("status"),
                "reason": rec.get("reason"),
                "layout": rec.get("layout"),
            })
    records = []
    for code, items in sorted(evidence.items()):
        if any(x["status"] == "NOW_EXTRACTABLE" for x in items):
            action = "REPLAY_AND_VALIDATE_VALUES"
        elif any(x["layout"] == "COMBINED_COLUMNS_REQUIRE_MAPPING" for x in items):
            action = "MAP_CONSOLIDATED_COLUMNS"
        elif any(x["layout"] == "REPEATED_STATEMENTS_REQUIRE_PERIOD_PROOF" for x in items):
            action = "VERIFY_REPORTING_PERIOD"
        elif any(x["status"] == "TEXT_UNAVAILABLE" for x in items):
            action = "REVIEW_TEXT_EXTRACTION"
        elif items:
            action = "REVIEW_LAYOUT_AND_ROWS"
        else:
            action = "NEEDS_DIAGNOSTIC"
        records.append(dict(code=code, action=action, evidence=items))
    return dict(asof=ledger["asof"], counts=queue["counts"],
                action_counts=dict(Counter(r["action"] for r in records)),
                records=records, historical_PIT_verified=False,
                trade_gate="BLOCKED", orders=[], executable_candidates=[])


def read_pinned(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("input digest mismatch")
    return json.loads(raw)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--ledger-sha256", required=True)
    p.add_argument("--diagnostic", nargs=2, action="append", default=[],
                   metavar=("PATH", "SHA256"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    result = classify(read_pinned(a.ledger, a.ledger_sha256),
                      [read_pinned(Path(f), h) for f, h in a.diagnostic])
    with a.out.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print("P2_RESIDUAL_TRIAGE:", json.dumps(result["action_counts"]))


if __name__ == "__main__":
    main()
