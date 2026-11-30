import hashlib,tempfile,unittest
from pathlib import Path
from collector.p4_notice_retry_ledger import merge
class RetryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],official_limit_certified=0,historical_PIT_verified=False)
        flags=dict(official_limit_verified=False,first_publication_verified=False,fill_verified=False)
        rows=[dict(code="sz.%06d"%i,day="2026-11-11",extension_sha256="a"*64,notice_original_verified=i<22,**flags) for i in range(23)]
        self.ledger=dict(self.base,records=rows,remaining=[rows[-1]],remaining_notice_tasks=1,notice_original_verified=22)
        raw=b"%PDF-test";(self.root/"test.pdf").write_bytes(raw)
        self.r=dict(rows[-1],original_notice_verified=True,file="test.pdf",source_sha256=hashlib.sha256(raw).hexdigest(),url="https://example.invalid")
        self.batch=dict(self.base,attempted=1,original_notice_leads_added=1,records=[self.r])
    def test_add(self):
        r=merge(self.ledger,[self.batch],[self.root])
        self.assertEqual(r["notice_original_verified"],23);self.assertEqual(r["retry_added"],1)
        self.assertEqual(self.ledger["notice_original_verified"],22)
        self.assertEqual(r["records"][:22],self.ledger["records"][:22])
    def test_tamper(self):
        (self.root/"test.pdf").write_bytes(b"%PDF-other")
        with self.assertRaises(ValueError):merge(self.ledger,[self.batch],[self.root])
    def test_duplicate(self):
        with self.assertRaises(ValueError):merge(self.ledger,[self.batch,self.batch],[self.root,self.root])
    def test_missing(self):
        with self.assertRaises(ValueError):merge(self.ledger,[],[])
    def test_unverified(self):
        self.r["original_notice_verified"]=False;self.batch["original_notice_leads_added"]=0
        self.assertEqual(merge(self.ledger,[self.batch],[self.root])["remaining_notice_tasks"],1)
