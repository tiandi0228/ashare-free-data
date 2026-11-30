import unittest
from collector.p2_industry_snapshot_probe import inspect
class IndustryTests(unittest.TestCase):
    def raw(self,*rows):
        return ("updateDate,code,code_name,industry,industryClassification\n"+"\n".join(rows)+"\n").encode()
    def test_standards(self):
        r=inspect(self.raw("2026-11-23,sz.000001,A,Bank,SW","2026-11-23,sz.000001,A,Finance,CSRC"),"2026-11-25",{"sz.000001"})
        self.assertEqual(r["coverage_by_standard"],{"SW":1,"CSRC":1})
    def test_future(self):
        r=inspect(self.raw("2026-11-30,sz.000001,A,Bank,SW"),"2026-11-25",{"sz.000001"})
        self.assertEqual(r["coverage_by_standard"],{});self.assertEqual(r["issues"]["future_update_date"],1)
    def test_duplicate(self):
        row="2026-11-23,sz.000001,A,Bank,SW"
        with self.assertRaises(ValueError):inspect(self.raw(row,row),"2026-11-25",{"sz.000001"})
    def test_outside(self):
        self.assertEqual(inspect(self.raw("2026-11-23,sz.000002,A,Bank,SW"),"2026-11-25",{"sz.000001"})["coverage_by_standard"],{})
