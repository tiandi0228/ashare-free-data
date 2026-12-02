import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class DatedHeading(unittest.TestCase):
    def sample(self):
        return statement("五、净利润    12.00    10.00").replace("合并资产负债表","（一）截至 2026 年 9 月 30 日和 2025 年 12 月 31 日的合并资产负债表").replace("合并利润表","（二）2026 年 1-9 月和 2025 年 1-9 月的合并利润表").replace("合并现金流量表","（三）2026 年 1-9 月和 2025 年 1-9 月的合并现金流量表")
    def test_exact_period_and_scope(self):
        self.assertEqual(extract(self.sample(),"sh.603108"),extract(statement("五、净利润    12.00    10.00"),"sh.603108"))
    def test_parent_boundary(self):
        self.assertEqual(extract(self.sample()+"\n（四）截至2026年9月30日和2025年12月31日的母公司资产负债表\n经营活动产生的现金流量净额  99.00  88.00","sh.603108")["operating_cash_flow"],"20.00")
    def test_reject_wrong_period_or_scope(self):
        for s in (self.sample().replace("1-9 月","7-9 月"),self.sample().replace("合并利润表","合并及公司利润表")):
            with self.subTest(s=s),self.assertRaises(ValueError):extract(s,"sh.603108")
if __name__=="__main__":unittest.main()
