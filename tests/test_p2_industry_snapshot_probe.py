import unittest
from collector.p2_industry_snapshot_probe import inspect
class IndustryTests(unittest.TestCase):
    def raw(self,*rows):
        return ("updateDate,code,code_name,industry,industryClassification\n"+"\n".join(rows)+"\n").encode()
    def test_standards(self):
        r=inspect(self.raw("2026-11-23,sz.000001,A,Bank,SW","2026-11-23,sz.000001,A,Finance,CSRC"),"2026-11-25",{"sz.000001"})
        self.assertEqual(r["coverage_by_standard"],{"SW":1,"CSRC":1})
    def test_future(self):
        r=inspect(self.raw("2026-11-30,sz.000001,A,Bank,SW"),"2026-11-25",{"sz.000001"})
        self.assertEqual(r["coverage_by_standard"],{});self.assertEqual(r["issues"]["future_update_date"],1)
    def test_duplicate(self):
        row="2026-11-23,sz.000001,A,Bank,SW"
        with self.assertRaises(ValueError):inspect(self.raw(row,row),"2026-11-25",{"sz.000001"})
    def test_outside(self):
        self.assertEqual(inspect(self.raw("2026-11-23,sz.000002,A,Bank,SW"),"2026-11-25",{"sz.000001"})["coverage_by_standard"],{})
    def test_login_failure_receipt(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from collector.p2_industry_snapshot_probe import run
        class FailedClient:
            def login(self):return SimpleNamespace(error_code="1001",error_msg="connection unavailable")
            def query_stock_industry(self,**kwargs):raise AssertionError("must not query after failed login")
        inp=dict(asof="2026-11-25",trade_gate="BLOCKED",historical_PIT_verified=False,orders=[],executable_candidates=[],universe=["sz.%06d"%i for i in range(3194)])
        with tempfile.TemporaryDirectory() as tmp:
            r=run(inp,Path(tmp)/"originals",FailedClient())
        self.assertEqual(r["membership_certified"],0)
        self.assertEqual(len(r["snapshots"]),2)
        self.assertTrue(all(x["status"]=="UNAVAILABLE" for x in r["snapshots"]))
        self.assertEqual(r["login_attempts"][0]["error_code"],"1001")
        self.assertEqual(r["trade_gate"],"BLOCKED")
