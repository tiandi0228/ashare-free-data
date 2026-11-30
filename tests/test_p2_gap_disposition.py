import unittest
from collector.p2_gap_disposition import build,FROZEN
class DispositionTests(unittest.TestCase):
    def setUp(self):
        base=dict(asof="2026-11-25",trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
        rows=[dict(code="sz.%06d"%i,recovered_at_new_cutoff=i>=19,extension_sha256="a"*64,trailing_tradable_observations=5) for i in range(3194)]
        self.agg=dict(base,target_asof=base["asof"],results=rows,accepted_issuers=3194,research_feature_issuers=3175)
        self.q=dict(base,source_artifact_sha256=FROZEN,tasks=[dict(issuer=r["code"],extension_sha256=r["extension_sha256"],trailing_tradable_observations=5,additional_consecutive_observations_needed=16) for r in rows[:19]])
        self.t=dict(base,records=[dict(issuer=r["code"],extension_sha256=r["extension_sha256"],status="RETROSPECTIVE_INTERVAL_MATCH",official_certified=False,first_publication_verified=False) for r in rows[:19]])
    def check(self,extensions=()):return build(self.agg,self.q,self.t,extensions)
    def test_full_explained_not_features(self):
        r=self.check();self.assertEqual(r["retrospective_explained"],19);self.assertEqual(r["feature_valid"],3175);self.assertEqual(r["feature_invalid"],19);self.assertTrue(all(not x["eligible_for_trading"] for x in r["records"]))
    def test_delist(self):
        self.t["records"][0]["status"]="DELISTING_TAIL_RETROSPECTIVELY_EXPLAINED"
        r=self.check()["records"][0];self.assertEqual(r["action"],"EXCLUDE_DELISTED");self.assertIsNone(r["additional_active_sessions_needed"])
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.check([dict(self.t,records=[self.t["records"][0]])])
    def test_digest(self):
        self.t["records"][0]["extension_sha256"]="b"*64
        with self.assertRaises(ValueError):self.check()
    def test_unresolved(self):
        self.t["records"][0]["status"]="ADDITIONAL_INTERVAL_EVIDENCE_REQUIRED"
        with self.assertRaises(ValueError):self.check()
