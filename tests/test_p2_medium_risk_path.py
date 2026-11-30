import unittest
from collector.p2_medium_risk_path import path_risk
class RiskPathTests(unittest.TestCase):
    def test_entry_day(self):
        r=path_risk({"a":{"open":"10","low":"9"},"b":{"low":"10"}},["a","b"],700)
        self.assertEqual(r["first_budget_breach_day"],"a")
        self.assertTrue(r["entry_day_breach"])
    def test_later_day(self):
        r=path_risk({"a":{"open":"10","low":"10"},"b":{"low":"9"}},["a","b"],700)
        self.assertEqual(r["first_budget_breach_day"],"b")
        self.assertFalse(r["entry_day_breach"])
    def test_no_breach(self):
        r=path_risk({"a":{"open":"10","low":"10"}},["a"],700)
        self.assertIsNone(r["first_budget_breach_day"])
    def test_invalid_lot(self):
        with self.assertRaises(ValueError):path_risk({"a":{"open":"10","low":"9"}},["a"],101)
