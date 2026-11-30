import unittest
from collector.p2_alternative_risk_attribution import build,KINDS
class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.r=dict(asof="2026-11-25",issuer_count=3194,trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False,execution_verified=False,selected_strategy=None,independent_holdout_verified=False,details=[],summary={})
        for k in KINDS:
            self.r["details"].extend([dict(code="sz.000001",signal_day="2026-11-03",kind=k,status="PRICED_EXIT_PROXY",exit_reason="GAP_BELOW_STOP",net_capital_return_pct="-4.0000",loss_budget_breached=True,execution_verified=False),dict(code="sz.000002",signal_day="2026-11-03",kind=k,status="RIGHT_CENSORED")])
            self.r["summary"][k]=dict(signals=2,status_counts={"PRICED_EXIT_PROXY":1,"RIGHT_CENSORED":1},priced=1,positive=0,mean_net_capital_proxy_pct="-4.0000",loss_budget_breaches=1)
    def test_attribution(self):
        r=build(self.r)["summary"][KINDS[0]]
        self.assertEqual(r["exit_reasons"]["GAP_BELOW_STOP"]["breaches"],1)
        self.assertEqual(r["unpriced_statuses"]["RIGHT_CENSORED"],1)
    def test_duplicate(self):
        self.r["details"].append(self.r["details"][0])
        with self.assertRaises(ValueError):build(self.r)
    def test_summary(self):
        self.r["summary"][KINDS[0]]["priced"]=2
        with self.assertRaises(ValueError):build(self.r)
    def test_gate(self):
        self.r["execution_verified"]=True
        with self.assertRaises(ValueError):build(self.r)
