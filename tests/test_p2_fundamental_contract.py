import unittest
from collector.p2_fundamental_contract import evaluate,build
class FundamentalTests(unittest.TestCase):
    def setUp(self):
        self.r=dict(code="sz.000001",period_end="2026-09-30",published_on="2026-10-30",statement_scope="CONSOLIDATED_CUMULATIVE_YOY",currency="CNY",unit="CNY",source_sha256="a"*64,source_type="ISSUER_FINANCIAL_REPORT",revenue="120",prior_revenue="100",net_profit="20",prior_net_profit="10",operating_cash_flow="25",assets="100",liabilities="50",official_original_verified=True,first_publication_verified=True,extraction_verified=True)
    def test_score(self):
        self.assertEqual(evaluate(self.r,"2026-11-25")["fundamental_score"],100)
        self.assertEqual(build([self.r],"2026-11-25")["officially_certified"],0)
    def test_same_day(self):
        self.assertIsNone(evaluate(self.r,"2026-10-30")["fundamental_score"])
    def test_future(self):
        self.assertIsNone(evaluate(self.r,"2026-10-29")["fundamental_score"])
    def test_unverified(self):
        self.r["first_publication_verified"]=False
        self.assertIsNone(evaluate(self.r,"2026-11-25")["fundamental_score"])
    def test_stale(self):
        self.assertIsNone(evaluate(self.r,"2027-05-01")["fundamental_score"])
    def test_unit(self):
        self.r["unit"]="THOUSANDS"
        with self.assertRaises(ValueError):evaluate(self.r,"2026-11-25")
    def test_duplicate(self):
        with self.assertRaises(ValueError):build([self.r,self.r],"2026-11-25")
