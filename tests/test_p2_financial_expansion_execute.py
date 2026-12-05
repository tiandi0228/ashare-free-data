import unittest
from tests.test_p2_financial_expansion_plan import ExpansionTests
from collector.p2_financial_expansion_plan import build
from collector.p2_financial_expansion_execute import validate
class ExecutionTests(unittest.TestCase):
    def fixture(self):
        a,l=ExpansionTests().fixture();p=build(a,l);p["ledger_sha256"]="a"*64
        return p,a,l
    def test_valid(self):
        p,a,l=self.fixture()
        self.assertEqual(len(validate(p,a,l,"a"*64)),20)
    def test_wrong_digest(self):
        p,a,l=self.fixture()
        with self.assertRaises(ValueError):validate(p,a,l,"b"*64)
    def test_altered_queue(self):
        p,a,l=self.fixture();p["batches"][0]["codes"][0]=p["existing_codes"][0]
        with self.assertRaises(ValueError):validate(p,a,l,"a"*64)
