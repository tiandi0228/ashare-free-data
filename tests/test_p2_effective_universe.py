import unittest
from collector.p2_effective_universe import build
class UniverseTests(unittest.TestCase):
    def setUp(self):
        base=dict(trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
        self.a=dict(base,target_asof="2026-11-25",universe_issuers=2,accepted_issuers=2,full_universe_observed=True,unobserved_issuers=0,research_feature_issuers=1,research_gap_issuers=1,results=[dict(code="sz.000001",recovered_at_new_cutoff=True,extension_sha256="a"*64),dict(code="sz.000002",recovered_at_new_cutoff=False,extension_sha256="b"*64)])
        self.d=dict(base,asof="2026-11-25",universe=2,official_certified=0,feature_valid=1,feature_invalid=1,retrospective_explained=1,unexplained=0,records=[dict(code="sz.000002",extension_sha256="b"*64,action="WAIT_CONTIGUOUS_ACTIVE_WINDOW",additional_active_sessions_needed=7,feature_valid=False,eligible_for_trading=False,first_publication_verified=False)])
    def check(self):return build(self.a,self.d)
    def test_accounted_not_trade_ready(self):
        r=self.check()
        self.assertEqual(r["accounted_universe_coverage_pct"],"100.0000")
        self.assertEqual(r["raw_feature_coverage_pct"],"50.0000")
        self.assertEqual(r["research_ready_codes"],["sz.000001"])
        self.assertTrue(all(not x["eligible_for_trading"] for x in r["records"]))
    def test_unexplained(self):
        self.d.update(records=[],retrospective_explained=0,unexplained=1)
        self.assertEqual(self.check()["accounted_universe_coverage_pct"],"50.0000")
    def test_future(self):
        self.d["asof"]="2026-11-26"
        with self.assertRaises(ValueError):self.check()
    def test_duplicate(self):
        self.d["records"]*=2
        with self.assertRaises(ValueError):self.check()
    def test_digest(self):
        self.d["records"][0]["extension_sha256"]="a"*64
        with self.assertRaises(ValueError):self.check()
    def test_promotion(self):
        self.d["records"][0]["eligible_for_trading"]=True
        with self.assertRaises(ValueError):self.check()
