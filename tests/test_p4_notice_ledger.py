import hashlib,tempfile,unittest
from pathlib import Path
from collector.p4_notice_ledger import build
class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.roots=[Path(self.temp.name)/str(i) for i in range(5)]
        for r in self.roots:r.mkdir()
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],official_limit_certified=0,historical_PIT_verified=False)
        self.q=dict(base,source_artifact_sha256="a"*64,tasks=[dict(code="sh.600%03d"%i,day="2026-11-03",priority="P1_DIRECTIONAL",extension_sha256="b"*64) for i in range(23)])
        def row(i,root,verified):
            t=self.q["tasks"][i];r=dict(code=t["code"],day=t["day"],extension_sha256=t["extension_sha256"],original_notice_verified=verified,official_limit_verified=False,first_publication_verified=False,fill_verified=False)
            if verified:
                raw=b"%PDF-test";name=t["code"]+".pdf";(root/name).write_bytes(raw)
                r.update(file=name,source_sha256=hashlib.sha256(raw).hexdigest(),url="https://example.invalid")
            return r
        self.l=dict(base,original_notice_leads=5,records=[row(i,self.roots[0],True) for i in range(5)])
        self.b=[]
        for j,(lo,hi) in enumerate(((5,10),(10,15),(15,20),(20,23)),1):
            rows=[row(i,self.roots[j],i<17) for i in range(lo,hi)]
            self.b.append(dict(base,attempted=len(rows),original_notice_leads_added=sum(r["original_notice_verified"] for r in rows),records=rows))
    def run_ledger(self):return build(self.q,self.l,self.b,self.roots)
    def test_complete(self):
        r=self.run_ledger();self.assertEqual(r["notice_original_verified"],17);self.assertEqual(r["remaining_notice_tasks"],6);self.assertEqual(r["official_limit_certified"],0)
    def test_duplicate(self):
        self.b[0]["records"][0]=self.l["records"][0]
        with self.assertRaises(ValueError):self.run_ledger()
    def test_tamper(self):
        (self.roots[0]/self.l["records"][0]["file"]).write_bytes(b"%PDF-other")
        with self.assertRaises(ValueError):self.run_ledger()
    def test_missing(self):
        self.b[-1]["records"].pop();self.b[-1]["attempted"]-=1
        with self.assertRaises(ValueError):self.run_ledger()
    def test_unsafe(self):
        self.b[0]["records"][0]["fill_verified"]=True
        with self.assertRaises(ValueError):self.run_ledger()
