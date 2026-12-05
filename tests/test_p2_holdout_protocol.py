import unittest
from collector.p2_holdout_protocol import build
from collector.p2_short_parameter_grid import GRID
class HoldoutTests(unittest.TestCase):
    def setUp(self):
        self.g=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False,selected_variant=None,grid=[dict(variant=n,stop=s,target=t,mean_capital_proxy_pct=None if n=="BASE" else "-0.9") for n,s,t in GRID])
    def test_dates(self):
        r=build(self.g)
        self.assertGreater(r["signal_days"][0],r["protocol_freeze_day"])
        self.assertLess(r["signal_days"][-1],r["outcome_buffer_days"][0])
        self.assertEqual(len(r["outcome_buffer_days"]),5)
        self.assertFalse(r["independent_holdout_verified"])
    def test_selection(self):
        self.g["selected_variant"]="B"
        with self.assertRaises(ValueError):build(self.g)
    def test_changed_grid(self):
        self.g["grid"][0]["stop"]="0.01"
        with self.assertRaises(ValueError):build(self.g)
    def test_gate(self):
        self.g["trade_gate"]="OPEN"
        with self.assertRaises(ValueError):build(self.g)
