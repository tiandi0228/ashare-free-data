import unittest
from collector.p2_financial_total_revenue_evidence import classify
class TotalRevenue(unittest.TestCase):
    def sample(self,rows):
        return dict(headings=[[10,"合并利润表"],[20,"母公司利润表"]],revenue_rows=rows)
    def test_separate_total(self):
        r=classify(self.sample([[12,"一、营业总收入     74,044,332,688.88    65,757,782,457.01"],[22,"一、营业总收入  1.00  2.00"]]))
        self.assertEqual(r["raw_amounts"],["74044332688.88","65757782457.01"])
        self.assertFalse(r["generic_revenue_eligible"])
    def test_reject_ambiguous(self):
        for rows in ([[22,"一、营业总收入  1.00  2.00"]],[[12,"一、营业总收入  1.00  2.00  3.00  4.00"]],[[12,"一、营业总收入  1.00  2.00"],[13,"一、营业总收入  3.00  4.00"]],[[12,"营业收入  1.00  2.00"]]):
            with self.subTest(rows=rows):
                self.assertEqual(classify(self.sample(rows))["status"],"UNRESOLVED_TOTAL_REVENUE")
if __name__=="__main__":unittest.main()
