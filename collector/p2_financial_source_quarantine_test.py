import tempfile,unittest
from pathlib import Path
from collector.p2_financial_batch_extract import run,target
def row(code,ident,url,flag=False):
    return dict(code=code,status="SINGLE_REPORT_DISCOVERED",revisions=[],reports=[dict(announcement_id=ident,index_date="2026-10-30",url=url,first_publication_verified=flag)])
class QuarantineTests(unittest.TestCase):
    def test_mismatch_preserves_batch_and_never_fetches(self):
        rows=[row("sh.600001","1","https://example.org/1.PDF"),row("sh.600002","2","https://static.cninfo.com.cn/finalpage/2026-10-30/2.PDF",True),row("sh.600003","3","https://static.cninfo.com.cn/finalpage/2026-10-30/3.PDF")]
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
        calls=[]
        def fetch(url):
            calls.append(url)
            return b"not a PDF"
        with tempfile.TemporaryDirectory() as d:
            result=run(dict(base,requested=3,single_report_discovered=3,records=rows),Path(d),dict(base,records=[]),fetch=fetch)
        self.assertEqual(calls,[rows[2]["reports"][0]["url"]])
        self.assertEqual(result["source_rejected"],2)
        self.assertEqual(result["pdf_captured"],0)
        self.assertEqual([r["status"] for r in result["records"]],["DISCOVERY_UNRESOLVED","DISCOVERY_UNRESOLVED","EXTRACTION_UNRESOLVED"])
        self.assertEqual(result["trade_gate"],"BLOCKED")
        with self.assertRaisesRegex(ValueError,"wrong source"):target(rows[0])
    def test_invalid_identity_still_raises(self):
        with self.assertRaisesRegex(ValueError,"invalid issuer"):target(row("invalid","1","https://example.org/1.PDF"))
if __name__=="__main__":unittest.main()
