import unittest
from tests.test_p2_financial_expansion_plan import ExpansionTests
from collector.p2_financial_expansion_plan import build as pilot
from collector.p2_financial_scale_plan import build
class ScaleTests(unittest.TestCase):
    def fixture(self):
        a,l=ExpansionTests().fixture()
        p=pilot(a,l);l["unique_value_issuers"]=0
        return a,p,l
    def test_scope(self):
        a,p,l=self.fixture();r=build(a,p,l)
        codes=[c for b in r["batches"] for c in b["codes"]]
        self.assertEqual(len(r["batches"]),20)
        self.assertEqual(len(set(codes)),400)
        self.assertEqual(len(r["original_pilot_codes"]),100)
        self.assertFalse(set(codes)&set(r["original_pilot_codes"]))
        self.assertEqual(sum(c.startswith("sh.") for c in codes),200)
        self.assertEqual(len(r["missing_original_pilot"]),80)
        self.assertEqual(len(r["offline_parser_queue"]),20)
    def test_wrong_scope(self):
        a,p,l=self.fixture();p["batches"][0]["codes"][0]=p["existing_codes"][0]
        with self.assertRaises(ValueError):build(a,p,l)
