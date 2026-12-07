import unittest
from collector.p2_financial_batch_extract import target,verify_pdf
class BatchExtractTests(unittest.TestCase):
    def setUp(self):
        self.r=dict(code="sh.600066",status="SINGLE_REPORT_DISCOVERED",revisions=[],reports=[dict(announcement_id="1225604484",index_date="2026-10-15",url="https://static.cninfo.com.cn/finalpage/2026-10-15/1225604484.PDF",first_publication_verified=False)])
    def test_target(self):
        self.assertEqual(target(self.r)[0],"sh.600066")
    def test_other_host(self):
        self.r["reports"][0]["url"]="https://example.com/report.pdf"
        with self.assertRaises(ValueError):target(self.r)
    def test_revision(self):
        self.r["revisions"]=[{}]
        with self.assertRaises(ValueError):target(self.r)
    def test_pdf(self):
        self.assertEqual(len(verify_pdf(b"%PDF-1.4")),64)
        with self.assertRaises(ValueError):verify_pdf(b"<html>")
    def test_unresolved(self):
        self.r["status"]="NO_MATCH_NOT_PROOF_OF_ABSENCE"
        self.assertIsNone(target(self.r))
