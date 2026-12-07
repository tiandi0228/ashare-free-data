import unittest
from collector.p2_financial_pilot_closeout import gaps
class CloseoutTests(unittest.TestCase):
    def fixture(self):
        codes=["sh.%06d"%(600000+i) for i in range(100)]
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
        p=dict(**base,existing_codes=codes[:20],batches=[dict(index=i,codes=codes[i*20:(i+1)*20]) for i in range(1,5)])
        l=dict(**base,unique_value_issuers=1,records=[dict(code=codes[0],status="VALUES_RESEARCH_ONLY"),dict(code=codes[1],status="PDF_ONLY"),dict(code=codes[2],status="VALUE_CONFLICT_REVIEW")])
        return p,l
    def test_partition(self):
        p,l=self.fixture();r=gaps(p,l)
        self.assertEqual(len(r["missing_pdf"]),97)
        self.assertEqual(len(r["parse_pending"]),1)
        self.assertEqual(len(r["conflicts"]),1)
        self.assertEqual(r["value_issuers"],1)
    def test_out_of_scope(self):
        p,l=self.fixture();l["records"][0]["code"]="sz.000001"
        with self.assertRaises(ValueError):gaps(p,l)
    def test_duplicate_target(self):
        p,l=self.fixture();p["batches"][0]["codes"][0]=p["existing_codes"][0]
        with self.assertRaises(ValueError):gaps(p,l)
