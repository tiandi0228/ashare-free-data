import json,unittest
from collector.p4_residual_cross_vendor import compare
class CrossVendorTests(unittest.TestCase):
    def setUp(self):
        self.t=dict(code="sz.002861",prior_day="2026-11-10",day="2026-11-11",prior_vendor_close="10",flat_vendor_price="11")
        self.b=dict(rc=0,data=dict(code="002861",market=0,klines=["2026-11-10,10,10,10,10,100","2026-11-11,11,11,11,11,100"]))
    def check(self):return compare(json.dumps(self.b).encode(),self.t)
    def test_match(self):self.assertTrue(self.check()["both_match"])
    def test_mismatch(self):
        self.b["data"]["klines"][1]="2026-11-11,11,11,11,10.99,100"
        self.assertFalse(self.check()["both_match"])
    def test_wrong_issuer(self):
        self.b["data"]["code"]="002862"
        with self.assertRaises(ValueError):self.check()
    def test_wrong_day(self):
        self.b["data"]["klines"][1]="2026-11-12,11,11,11,11,100"
        with self.assertRaises(ValueError):self.check()
