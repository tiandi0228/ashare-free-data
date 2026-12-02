import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from collector.p2_financial_residual_triage import classify, read_pinned


SAFE = dict(historical_PIT_verified=False, trade_gate="BLOCKED",
            orders=[], executable_candidates=[])
ASOF = "2026-11-25"


def fixture():
    codes = ["sz.%06d" % i for i in range(1, 501)]
    records = [
        dict(code=c, status="PDF_ONLY", versions=[dict(source_sha256="a"*64)])
        for c in codes[:6]
    ]
    records.append(dict(code=codes[6], status="VALUES_RESEARCH_ONLY",
                        versions=[dict(source_sha256="b"*64)]))
    return dict(SAFE, asof=ASOF, target_issuers=500, records=records,
                missing_attempted=codes[7:], unattempted=[],
                unique_pdf_issuers=7, unique_value_issuers=1,
                conflict_issuers=0, attempted_issuers=500)


def diagnostic(*records, **overrides):
    return dict({**SAFE, "asof": ASOF, "records": list(records)}, **overrides)


def rec(i, **fields):
    return dict(code="sz.%06d" % i, source_sha256="a"*64, **fields)


class ResidualTriageTest(unittest.TestCase):
    def test_partition_and_priority(self):
        ledger = fixture()
        original = copy.deepcopy(ledger)
        d = diagnostic(
            rec(1, status="NOW_EXTRACTABLE"),
            rec(2, layout="COMBINED_COLUMNS_REQUIRE_MAPPING"),
            rec(3, layout="REPEATED_STATEMENTS_REQUIRE_PERIOD_PROOF"),
            rec(4, status="TEXT_UNAVAILABLE"),
            rec(5, reason="ambiguous row"),
            rec(7, status="NOW_EXTRACTABLE"),
        )
        result = classify(ledger, [d, diagnostic(rec(1, status="TEXT_UNAVAILABLE"))])
        self.assertEqual([r["action"] for r in result["records"]], [
            "REPLAY_AND_VALIDATE_VALUES", "MAP_CONSOLIDATED_COLUMNS",
            "VERIFY_REPORTING_PERIOD", "REVIEW_TEXT_EXTRACTION",
            "REVIEW_LAYOUT_AND_ROWS", "NEEDS_DIAGNOSTIC",
        ])
        self.assertEqual(sum(result["action_counts"].values()), 6)
        self.assertEqual(result["counts"], dict(missing_original=493,
                         unattempted=0, parse_pending=6, review=0, values=1))
        self.assertEqual(ledger, original)
        for k, v in SAFE.items():
            self.assertEqual(result[k], v)

    def test_epoch_mismatch(self):
        with self.assertRaisesRegex(ValueError, "epoch mismatch"):
            classify(fixture(), [diagnostic(rec(1), asof="2026-11-26")])

    def test_duplicate_diagnostic(self):
        with self.assertRaisesRegex(ValueError, "duplicate diagnostic"):
            classify(fixture(), [diagnostic(rec(1), rec(1))])

    def test_original_mismatch(self):
        row = rec(1)
        row["source_sha256"] = "b"*64
        with self.assertRaisesRegex(ValueError, "original mismatch"):
            classify(fixture(), [diagnostic(row)])

    def test_ambiguous_original(self):
        ledger = fixture()
        ledger["records"][0]["versions"] *= 2
        with self.assertRaisesRegex(ValueError, "ambiguous original"):
            classify(ledger, [diagnostic(rec(1))])

    def test_unsafe_diagnostic(self):
        with self.assertRaisesRegex(ValueError, "unsafe report"):
            classify(fixture(), [diagnostic(rec(1), trade_gate="OPEN")])

    def test_empty_diagnostics(self):
        result = classify(fixture(), [])
        self.assertEqual(result["action_counts"], {"NEEDS_DIAGNOSTIC": 6})

    def test_pinned_json(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/"data.json"
            p.write_text(json.dumps({"a": 1}))
            self.assertEqual(read_pinned(p, hashlib.sha256(p.read_bytes()).hexdigest()), {"a": 1})
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                read_pinned(p, "0"*64)


if __name__ == "__main__":
    unittest.main()
