import unittest
from collector.p2_financial_expansion_plan import build
class ExpansionTests(unittest.TestCase):
    def fixture(self):
        codes=["sh.%06d"%(600000+i) for i in range(1597)]+["sz.%06d"%i for i in range(1597)]
        safe=dict(trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
        a=dict(**safe,target_asof="2026-11-25",accepted_issuers=3194,full_universe_observed=True,results=[dict(code=c) for c in codes])
        l=dict(**safe,asof="2026-11-25",unique_pdf_issuers=20,records=[dict(code=c,status="PDF_ONLY") for c in codes[:20]])
        return a,l
    def test_plan(self):
        a,l=self.fixture();r=build(a,l)
        c=[c for b in r["batches"] for c in b["codes"]]
        self.assertEqual(len(set(c)),80)
        self.assertEqual(len(r["batches"]),4)
        self.assertFalse(set(c)&set(r["existing_codes"]))
        self.assertEqual(sum(x.startswith("sh.") for x in c),40)
    def test_duplicate(self):
        a,l=self.fixture();l["records"][1]=l["records"][0]
        with self.assertRaises(ValueError):build(a,l)
    def test_unsafe(self):
        a,l=self.fixture();l["trade_gate"]="OPEN"
        with self.assertRaises(ValueError):build(a,l)
