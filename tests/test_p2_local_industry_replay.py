"""Offline local snapshot replay tests using synthetic source pages only."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from collector.p2_eastmoney_industry_observation import run
from collector.p2_local_industry_replay import replay
class LocalReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"raw"
        self.inp=dict(asof="2026-11-25",universe=["sh."+str(600000+i) for i in range(3194)],trade_gate="BLOCKED",historical_PIT_verified=False,orders=[],executable_candidates=[])
        def client(p):
            rows=[dict(f12="BK0001",f14="fixture")] if p["fs"].startswith("m:") else [dict(f12="600000",f13=1,f14="fixture")]
            return json.dumps(dict(rc=0,data=dict(total=len(rows),diff=rows))).encode()
        with patch("collector.p2_eastmoney_industry_observation.time.sleep"):
            self.report=run(self.inp,self.root,client)
    def check(self,r=None):
        with patch("collector.p2_eastmoney_industry_observation.time.sleep"),patch("collector.p2_eastmoney_industry_observation.build_opener",side_effect=AssertionError("network prohibited")):
            return replay(self.inp,self.report if r is None else r,self.root)
    def test_complete_offline_replay(self):
        r=self.check()
        self.assertTrue(r["evidence_replayed"])
        self.assertEqual(r["observed_unique"],1)
        self.assertEqual(len(r["missing_codes"]),3193)
        self.assertEqual(r["membership_certified"],0)
        self.assertFalse(r["historical_PIT_verified"])
        self.assertEqual(r["trade_gate"],"BLOCKED")
        self.assertEqual(r["rankings"],[])
    def test_tampered_raw_file(self):
        (self.root/"boards-1.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"SHA mismatch"):self.check()
    def test_missing_file(self):
        (self.root/"boards-1.json").unlink()
        with self.assertRaisesRegex(ValueError,"invalid evidence file"):self.check()
    def test_extra_file(self):
        (self.root/"extra.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"unexpected evidence files"):self.check()
    def test_traversal(self):
        r=copy.deepcopy(self.report);r["source_files"][0]["file"]="../boards-1.json"
        with self.assertRaisesRegex(ValueError,"unsafe evidence path"):self.check(r)
    def test_duplicate_manifest(self):
        r=copy.deepcopy(self.report);r["source_files"].append(r["source_files"][0])
        with self.assertRaisesRegex(ValueError,"unsafe evidence path"):self.check(r)
    def test_incomplete_observation(self):
        r=copy.deepcopy(self.report);r["boards_completed"]=0
        with self.assertRaisesRegex(ValueError,"incomplete observation"):self.check(r)
    def test_tampered_summary(self):
        r=copy.deepcopy(self.report);r["observed_unique"]=2
        with self.assertRaisesRegex(ValueError,"replay mismatch"):self.check(r)
    def test_unsafe_promotion(self):
        r=copy.deepcopy(self.report);r["historical_PIT_verified"]=True
        with self.assertRaisesRegex(ValueError,"unsafe observation"):self.check(r)
    def test_future_timestamp(self):
        r=copy.deepcopy(self.report);r["observed_at_utc"]="2999-01-01T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError,"invalid observation timestamp"):self.check(r)
