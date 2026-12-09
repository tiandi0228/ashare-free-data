import unittest
from collector.p2_financial_source_recovery_plan import candidate, plan
class SourceRecoveryTest(unittest.TestCase):
    def fixture(self):
        return dict(kind="reports",announcement_id="123",publication_flag=False,url="https://static.cninfo.com.cn/finalpage/2026-10-30/123.PDF",raw_path="finalpage/2026-10-30/123.PDF",host_matches=True,raw_path_matches=True,index_date="2026-10-31",title="某公司2026年第三季度报告")
    def test_one_day_date_difference(self):
        self.assertTrue(candidate(self.fixture())["requires_pdf_identity_and_year_check"])
    def test_reject_wrong_host(self):
        self.assertIsNone(candidate(dict(self.fixture(),url="https://example.com/finalpage/2026-10-30/123.PDF")))
    def test_reject_wrong_id(self):
        self.assertIsNone(candidate(dict(self.fixture(),announcement_id="124")))
    def test_reject_revision(self):
        self.assertIsNone(candidate(dict(self.fixture(),kind="revisions")))
    def test_reject_wide_date_gap(self):
        self.assertIsNone(candidate(dict(self.fixture(),index_date="2026-11-03")))
    def test_reject_unverified_raw_path(self):
        self.assertIsNone(candidate(dict(self.fixture(),raw_path_matches=False)))
    def test_reject_summary(self):
        self.assertIsNone(candidate(dict(self.fixture(),title="某公司2026年第三季度报告摘要")))
    def test_reject_publication_claim(self):
        self.assertIsNone(candidate(dict(self.fixture(),publication_flag=True)))
    def test_lowercase_pdf_and_short_title(self):
        row=dict(self.fixture(),url="https://static.cninfo.com.cn/finalpage/2026-10-30/123.pdf",raw_path="finalpage/2026-10-30/123.pdf",title="2026年三季度报告")
        self.assertEqual(candidate(row)["url"],row["url"])
    def test_case_mismatch_still_rejected(self):
        row=dict(self.fixture(),url="https://static.cninfo.com.cn/finalpage/2026-10-30/123.pdf")
        self.assertIsNone(candidate(row))
    def test_reject_suffix_extra(self):
        row=dict(self.fixture(),url="https://static.cninfo.com.cn/finalpage/2026-10-30/123.pdf.exe",raw_path="finalpage/2026-10-30/123.pdf.exe")
        self.assertIsNone(candidate(row))

    def test_malformed_candidate_fields_fail_closed(self):
        for key in ("announcement_id", "url", "raw_path", "index_date", "title"):
            for value in (None, 123, [], {}):
                with self.subTest(key=key, value=value):
                    self.assertIsNone(candidate(dict(self.fixture(), **{key: value})))
            row=self.fixture()
            del row[key]
            self.assertIsNone(candidate(row))
    def test_malformed_url_and_non_mapping(self):
        self.assertIsNone(candidate(dict(self.fixture(), url="https://[invalid")))
        for row in (None, [], "invalid"):
            self.assertIsNone(candidate(row))
    def test_truthy_non_boolean_provenance_rejected(self):
        for key in ("host_matches", "raw_path_matches"):
            self.assertIsNone(candidate(dict(self.fixture(), **{key: "false"})))

    def audit_fixture(self):
        return dict(asof="2026-11-25", requested=22, trade_gate="BLOCKED", historical_PIT_verified=False, records=[dict(code=f"sh.{600000+i}", category="AMBIGUOUS_ANNOUNCEMENT" if i<16 else "SOURCE_QUARANTINED", candidates=[self.fixture()]) for i in range(22)])
    def test_malformed_options_are_isolated(self):
        for options in (None, {}, "invalid", 123):
            report=self.audit_fixture()
            report["records"][16]["candidates"]=options
            out=plan(report)
            self.assertEqual(out["counts"], {"MANUAL_METADATA_REVIEW":17,"BOUNDED_PDF_RECOVERY_CANDIDATE":5})
            self.assertEqual(out["trade_gate"], "BLOCKED")
            self.assertEqual(out["orders"], [])
        report=self.audit_fixture()
        del report["records"][16]["candidates"]
        self.assertEqual(plan(report)["records"][16]["status"], "MANUAL_METADATA_REVIEW")
    def test_malformed_audit_scope_rejected(self):
        for report in (None, {}, dict(self.audit_fixture(), records=None), dict(self.audit_fixture(), requested=22.0)):
            with self.assertRaises(ValueError):
                plan(report)
        for row in (None, {}, dict(code=[], category="SOURCE_QUARANTINED")):
            report=self.audit_fixture()
            report["records"][16]=row
            with self.assertRaises(ValueError):
                plan(report)
