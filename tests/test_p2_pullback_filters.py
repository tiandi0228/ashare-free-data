import unittest
from collector.p2_pullback_filters import gap_ok,breadth_ok
class FilterTests(unittest.TestCase):
    def rows(self):return [dict(open="10",close="10") for _ in range(21)]
    def test_gap_pass(self):self.assertTrue(gap_ok(self.rows()))
    def test_gap_fail(self):
        w=self.rows();w[-1]["open"]="9.69"
        self.assertFalse(gap_ok(w))
    def test_gap_boundary(self):
        w=self.rows();w[-1]["open"]="10.3"
        self.assertTrue(gap_ok(w))
    def test_short(self):self.assertFalse(gap_ok(self.rows()[1:]))
    def test_breadth(self):
        self.assertTrue(breadth_ok(40,100,100))
        self.assertFalse(breadth_ok(39,100,100))
    def test_coverage(self):
        self.assertFalse(breadth_ok(97,97,100))
        self.assertFalse(breadth_ok(0,0,100))
