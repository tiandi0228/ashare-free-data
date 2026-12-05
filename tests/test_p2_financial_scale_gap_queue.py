import unittest
from collector.p2_financial_scale_gap_queue import build
class GapQueueTests(unittest.TestCase):
    def fixture(self):
        codes=["sh.%06d"%(600000+i) for i in range(500)]
        return dict(asof="2026-11-25",attempted_issuers=220,unique_pdf_issuers=193,unique_value_issuers=104,conflict_issuers=0,records=[dict(code=c,status="VALUES_RESEARCH_ONLY" if i<104 else "PDF_ONLY") for i,c in enumerate(codes[:193])],missing_attempted=codes[193:220],unattempted=codes[220:],historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    def test_partition(self):
        r=build(self.fixture());self.assertEqual(r["counts"],dict(missing_original=27,unattempted=280,parse_pending=89,review=0,values=104))
        self.assertEqual([len(b["codes"]) for b in r["retry_batches"]],[20,7])
        self.assertEqual([len(b["codes"]) for b in r["offline_batches"]],[20,20,20,20,9])
    def test_overlap(self):
        l=self.fixture();l["missing_attempted"][0]=l["records"][0]["code"]
        with self.assertRaises(ValueError):build(l)
    def test_bad_counts(self):
        l=self.fixture();l["unique_value_issuers"]+=1
        with self.assertRaises(ValueError):build(l)
