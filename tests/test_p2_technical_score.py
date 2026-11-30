import unittest
from collector.p2_technical_score import score
from collector.p4_curated_session_exit import sessions_between
class TechnicalTests(unittest.TestCase):
    def rows(self):
        days=sessions_between("2026-07-01","2026-11-25")[-60:]
        return [dict(date=d,close=str(100+i),open=str(100+i),volume="150" if i==59 else "100",tradestatus="1") for i,d in enumerate(days)]
    def test_strong(self):
        s=score(self.rows())
        self.assertEqual(s["technical_score"],100)
        self.assertEqual(s["trend_score"],50)
    def test_gap(self):
        w=self.rows();w[-1]["open"]="180"
        self.assertEqual(score(w)["risk_score"],15)
    def test_volume(self):
        w=self.rows();w[-1]["volume"]="400"
        self.assertEqual(score(w)["volume_score"],0)
    def test_halt(self):
        w=self.rows();w[-10]["tradestatus"]="0"
        self.assertIsNone(score(w))
    def test_incomplete(self):
        self.assertIsNone(score(self.rows()[1:]))
    def test_missing_session(self):
        w=self.rows();w[30]["date"]=w[29]["date"]
        self.assertIsNone(score(w))
    def test_historical_cutoff(self):
        w=self.rows()[:-1]
        day=w[-1]["date"]
        self.assertIsNone(score(w,day))
        days=sessions_between("2026-07-01",day)[-60:]
        past=[dict(date=d,close=str(100+i),open=str(100+i),volume="150" if i==59 else "100",tradestatus="1") for i,d in enumerate(days)]
        self.assertEqual(score(past,day)["technical_score"],100)
        self.assertIsNone(score(self.rows(),day))
