import hashlib,json,tempfile,unittest
from pathlib import Path
from collector.p4_evidence_matrix import build
from collector.p4_residual_cross_vendor import compare
class MatrixTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],official_limit_certified=0,historical_PIT_verified=False,source_artifact_sha256="a"*64)
        rows=[dict(code="sz.%06d"%i,day="2026-11-11",extension_sha256="b"*64,notice_original_verified=True) for i in range(22)]
        t=dict(code="sz.002861",day="2026-11-11",extension_sha256="b"*64,notice_original_verified=False)
        self.l=dict(base,records=rows+[t],remaining_notice_tasks=1)
        self.p=dict(t,prior_day="2026-11-10",prior_vendor_close="10",flat_vendor_price="11",vendor_price_replayed=True,official_limit_verified=False,fill_verified=False)
        self.pr=dict(base,records=[self.p],vendor_price_replayed=1)
        raw=json.dumps(dict(rc=0,data=dict(code="002861",market=0,klines=["2026-11-10,10,10,10,10,100","2026-11-11,11,11,11,11,100"]))).encode()
        self.file=self.root/"sz.002861-2026-11-11.json";self.file.write_bytes(raw)
        self.c=dict(t,status="MATCH",sha256=hashlib.sha256(raw).hexdigest(),official_limit_verified=False,fill_verified=False,**compare(raw,self.p))
        self.cr=dict(base,records=[self.c],attempted=1,cross_vendor_matches=1)
    def check(self):return build(self.l,self.pr,self.cr,self.root)
    def test_full_research_not_official(self):
        r=self.check();self.assertEqual(r["research_evidence_covered"],23);self.assertEqual(r["notice_original_verified"],22);self.assertEqual(r["official_limit_certified"],0)
    def test_tamper(self):
        self.file.write_bytes(b"bad")
        with self.assertRaises(ValueError):self.check()
    def test_receipt_mismatch(self):
        self.c["previous_close"]="9"
        with self.assertRaises(ValueError):self.check()
    def test_unavailable(self):
        self.c["status"]="UNAVAILABLE";self.cr["cross_vendor_matches"]=0
        self.assertEqual(self.check()["research_evidence_covered"],22)
    def test_scope(self):
        self.c["code"]="sz.002862"
        with self.assertRaises(ValueError):self.check()
