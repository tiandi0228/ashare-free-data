"""Offline regression for current industry observations; never certify historical data."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from collector.p2_eastmoney_industry_observation import parse,run
def response(rows,total=None):
    return json.dumps(dict(rc=0,data=dict(total=len(rows) if total is None else total,diff=rows))).encode()
def fixture():
    universe=["sh."+str(600000+i) for i in range(3194)]
    return dict(asof="2026-11-25",universe=universe,trade_gate="BLOCKED",historical_PIT_verified=False,orders=[],executable_candidates=[])
def board(c="BK0001"):
    return dict(f12=c,f14="fixture")
def member(c="600000",market=1):
    return dict(f12=c,f13=market,f14="fixture")
class EastmoneyObservationTest(unittest.TestCase):
    def execute(self,replies):
        replies=iter(replies)
        def client(params):
            r=next(replies)
            if isinstance(r,Exception):raise r
            return r
        with tempfile.TemporaryDirectory() as tmp,patch("collector.p2_eastmoney_industry_observation.time.sleep"):
            root=Path(tmp)/"raw"
            report=run(fixture(),root,client)
            import hashlib
            for r in report["source_files"]:
                self.assertEqual(hashlib.sha256((root/r["file"]).read_bytes()).hexdigest(),r["sha256"])
            self.assertEqual(report["membership_certified"],0)
            self.assertFalse(report["historical_PIT_verified"])
            self.assertEqual(report["rankings"],[])
            self.assertEqual(report["executable_candidates"],[])
            return report
    def test_complete_pages(self):
        r=self.execute([response([board()]),response([member()],2),response([member("600001")],2)])
        self.assertEqual(r["observed_unique"],2)
        self.assertEqual(r["boards_completed"],1)
        self.assertEqual(len(r["missing_codes"]),3192)
    def test_duplicate_board_rejected(self):
        r=self.execute([response([board(),board()])])
        self.assertEqual(r["boards_discovered"],0)
        self.assertEqual(r["observed_unique"],0)
    def test_duplicate_member_rejected(self):
        r=self.execute([response([board()]),response([member(),member()])])
        self.assertEqual(r["boards_completed"],0)
        self.assertEqual(r["observed_unique"],0)
    def test_conflict_quarantined(self):
        r=self.execute([response([board(),board("BK0002")]),response([member()]),response([member()])])
        self.assertEqual(r["observed_conflicts"],1)
        self.assertEqual(r["observed_unique"],0)
    def test_changing_total_rejected(self):
        r=self.execute([response([board()]),response([member()],2),response([member("600001")],3)])
        self.assertEqual(r["observed_unique"],0)
    def test_network_failure(self):
        r=self.execute([OSError("network unavailable")])
        self.assertEqual(r["observed_unique"],0)
        self.assertEqual(r["failures"][0]["scope"],"boards")
    def test_schema_errors(self):
        for raw in (b'{"rc":1}',b'{"rc":0,"data":{"total":true,"diff":[]}}',b'not JSON'):
            with self.assertRaises(ValueError):parse(raw)
    def test_dict_diff(self):
        self.assertEqual(parse(response({"0":board()},1)),(1,[board()]))
    def test_unknown_market_rejected(self):
        r=self.execute([response([board()]),response([member(market=9)])])
        self.assertEqual(r["observed_unique"],0)
    def test_outside_universe(self):
        r=self.execute([response([board()]),response([member("688001"),member("600000")])])
        self.assertEqual(r["observed_unique"],1)

class EndpointValidationTest(unittest.TestCase):
    def test_exact_provider_endpoint(self):
        from collector.p2_eastmoney_industry_observation import validate_endpoint
        for h in ("push2.eastmoney.com","82.push2.eastmoney.com"):
            validate_endpoint("https://"+h+"/api/qt/clist/get?pn=1")
    def test_foreign_endpoint_rejected(self):
        from collector.p2_eastmoney_industry_observation import validate_endpoint
        for u in ("https://push2.eastmoney.com.evil.example/api/qt/clist/get?pn=1","http://push2.eastmoney.com/api/qt/clist/get?pn=1","https://push2.eastmoney.com/","https://user@push2.eastmoney.com/api/qt/clist/get?pn=1","https://push2.eastmoney.com:444/api/qt/clist/get?pn=1"):
            with self.assertRaisesRegex(ValueError,"unexpected endpoint"):validate_endpoint(u)

class DelayRedirectTest(unittest.TestCase):
    def test_observed_delay_endpoint(self):
        from collector.p2_eastmoney_industry_observation import validate_endpoint
        validate_endpoint("https://push2delay.eastmoney.com/api/qt/clist/get?pn=1")
        with self.assertRaises(ValueError):
            validate_endpoint("https://push2delay.eastmoney.com.evil.example/api/qt/clist/get?pn=1")
    def test_redirect_preserves_scope(self):
        from collector.p2_eastmoney_industry_observation import IndustryRedirect
        from urllib.request import Request
        q="?fs=b%3ABK0001&pn=1&pz=100&fields=f12%2Cf13"
        req=Request("https://push2.eastmoney.com/api/qt/clist/get"+q)
        dst="https://push2delay.eastmoney.com/api/qt/clist/get"+q
        result=IndustryRedirect().redirect_request(req,None,302,"",{},dst)
        self.assertEqual(result.full_url,dst)
        with self.assertRaisesRegex(ValueError,"changed observation scope"):
            IndustryRedirect().redirect_request(req,None,302,"",{},dst.replace("pn=1","pn=2"))
        with self.assertRaisesRegex(ValueError,"unexpected endpoint"):
            IndustryRedirect().redirect_request(req,None,302,"",{},dst.replace("push2delay.eastmoney.com","evil.example"))
