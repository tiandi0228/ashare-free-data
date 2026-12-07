import unittest
from decimal import Decimal as D
from collector.p2_medium_budget_proxy import observe
class MediumBudgetTests(unittest.TestCase):
    def setUp(self):
        self.cal=["2026-11-02","2026-11-03","2026-11-04"]
        self.b={d:dict(open="10",high="10.1",low="9.9",close="10",tradestatus="1",volume="1000") for d in self.cal[1:]}
    def check(self):return observe(self.cal[0],self.b,self.cal,20)
    def test_gap(self):
        self.b[self.cal[2]].update(open="9",high="9.2",low="8.9",close="9.1")
        r=self.check();self.assertEqual(r["exit_reason"],"GAP_BELOW_STOP")
        self.assertLessEqual(D(r["planned_loss_cny"]),D("240"))
        self.assertGreaterEqual(D(r["planned_reward_cny"]),2*D(r["planned_loss_cny"])-D(".02"))
        self.assertTrue(r["loss_budget_breached"])
    def test_t1(self):
        self.b[self.cal[1]]["low"]="8"
        self.assertEqual(self.check()["status"],"RIGHT_CENSORED")
    def test_flat_entry(self):
        self.b[self.cal[1]].update(high="10",low="10")
        self.assertEqual(self.check()["status"],"ENTRY_FLAT_BAR_UNRESOLVED")
    def test_flat_exit(self):
        self.b[self.cal[2]].update(open="9",high="9",low="9",close="9")
        self.assertEqual(self.check()["status"],"EXIT_FLAT_BAR_UNRESOLVED")
    def test_dual(self):
        self.b[self.cal[2]].update(high="12",low="9")
        self.assertEqual(self.check()["status"],"AMBIGUOUS_DUAL_TOUCH")
