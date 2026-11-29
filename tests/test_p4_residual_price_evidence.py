import unittest
from collector.p4_residual_price_evidence import build
class ResidualPriceTests(unittest.TestCase):
    def setUp(self):
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],official_limit_certified=0,historical_PIT_verified=False,source_artifact_sha256="a"*64)
        rows=[dict(code="sz.%06d"%i,day="2026-11-11",extension_sha256="b"*64,notice_original_verified=i<22) for i in range(23)]
        self.ledger=dict(base,records=rows,remaining_notice_tasks=1)
        self.row=dict(rows[-1],prior_day="2026-11-10",prior_vendor_close="10.05",flat_vendor_price="11.06",hypotheses=[dict(side="UP",assumed_band_pct="10.00")])
        self.risk=dict(base,records=[self.row])
    def test_round(self):
        r=build(self.ledger,self.risk)
        self.assertEqual(r["records"][0]["hypothetical_upper"],"11.06")
        self.assertEqual(r["official_limit_certified"],0)
        self.assertFalse(r["records"][0]["fill_verified"])
    def test_down(self):
        self.row.update(flat_vendor_price="9.05",hypotheses=[dict(side="DOWN",assumed_band_pct="10.00")])
        self.assertEqual(build(self.ledger,self.risk)["records"][0]["side"],"DOWN")
    def test_digest(self):
        self.row["extension_sha256"]="c"*64
        with self.assertRaises(ValueError):build(self.ledger,self.risk)
    def test_mismatch(self):
        self.row["flat_vendor_price"]="11.05"
        with self.assertRaises(ValueError):build(self.ledger,self.risk)
