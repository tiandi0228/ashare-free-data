import unittest
from collector.p2_alternative_signals import classify
from collector.p4_curated_session_exit import sessions_between
class AlternativeTests(unittest.TestCase):
    def rows(self):
        days=sessions_between("2026-07-01","2026-11-25")[-60:]
        return [dict(date=d,close=str(10+i/10),high=str(10+i/10+.01),volume="100",tradestatus="1") for i,d in enumerate(days)]
    def test_breakout(self):
        w=self.rows();w[-1].update(close="17",high="17",volume="150")
        self.assertIn("VOLUME_BREAKOUT",classify(w))
    def test_pullback(self):
        w=self.rows()
        for r in w[-21:]:r.update(close="14",high="14.1")
        w[-2].update(close="14.1")
        w[-1].update(close="14.2",high="14.2")
        self.assertIn("TREND_PULLBACK",classify(w))
    def test_no_volume(self):
        w=self.rows();w[-1].update(close="17",high="17")
        self.assertNotIn("VOLUME_BREAKOUT",classify(w))
    def test_halt(self):
        w=self.rows();w[-2]["tradestatus"]="0"
        self.assertEqual(classify(w),[])
    def test_missing(self):
        self.assertEqual(classify(self.rows()[1:]),[])
    def reversal_rows(self):
        w=self.rows()
        for r in w[-21:-2]:r.update(close="15",high="15.1")
        w[-2].update(close="12",high="12.1")
        w[-1].update(close="12.3",high="12.3",volume="150")
        return w
    def test_low_reversal(self):
        self.assertIn("LOW_REVERSAL",classify(self.reversal_rows()))
    def test_reversal_without_volume(self):
        w=self.reversal_rows();w[-1]["volume"]="100"
        self.assertNotIn("LOW_REVERSAL",classify(w))
    def test_reversal_without_rebound(self):
        w=self.reversal_rows();w[-1]["close"]="12.1"
        self.assertNotIn("LOW_REVERSAL",classify(w))
