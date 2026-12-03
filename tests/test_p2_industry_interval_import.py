import unittest
from collector.p2_industry_interval_import import inspect
class IntervalTests(unittest.TestCase):
    def check(self,*rows):
        raw=("ts_code,l1_code,l1_name,in_date,out_date\n"+"\n".join(rows)+"\n").encode()
        return inspect(raw,["sz.000001"],"2026-11-25")
    def test_active(self):
        r=self.check("000001.SZ,A,Bank,20200101,")
        self.assertEqual(r["observed_membership"],1);self.assertEqual(r["membership_certified"],0)
    def test_boundary(self):
        r=self.check("000001.SZ,A,Bank,20200101,20261125","000001.SZ,B,Other,20261125,")
        self.assertEqual(r["records"][0]["sector"],"B")
    def test_future(self):
        self.assertEqual(self.check("000001.SZ,A,Bank,20261126,")["observed_membership"],0)
    def test_overlap(self):
        with self.assertRaises(ValueError):self.check("000001.SZ,A,Bank,20200101,","000001.SZ,B,Other,20210101,")
    def test_duplicate(self):
        row="000001.SZ,A,Bank,20200101,"
        with self.assertRaises(ValueError):self.check(row,row)
