import unittest
from tests.test_p2_financial_scale_plan import ScaleTests
from collector.p2_financial_scale_plan import build
from collector.p2_financial_scale_execute import validate
class ScaleExecutionTests(unittest.TestCase):
    def fixture(self):
        a,p,l=ScaleTests().fixture();s=build(a,p,l);s["ledger_sha256"]="a"*64
        return s,a,p,l
    def test_valid(self):
        s,a,p,l=self.fixture();self.assertEqual(len(validate(s,a,p,l,"a"*64,20)),20)
    def test_invalid_index(self):
        s,a,p,l=self.fixture()
        with self.assertRaises(ValueError):validate(s,a,p,l,"a"*64,21)
    def test_changed_digest(self):
        s,a,p,l=self.fixture()
        with self.assertRaises(ValueError):validate(s,a,p,l,"b"*64,1)
    def test_overlap(self):
        s,a,p,l=self.fixture();s["batches"][0]["codes"][0]=s["original_pilot_codes"][0]
        with self.assertRaises(ValueError):validate(s,a,p,l,"a"*64,1)
