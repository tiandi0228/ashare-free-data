import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class AdjustmentAppendix(unittest.TestCase):
    def setUp(self):
        self.base=statement("五、净利润    12.00    10.00")
        self.appendix="\n（三）2026 年起首次执行新会计准则或准则解释等涉及调整首次执行当年年初的财务报表\n调整当年年初财务报表的原因说明\n合并资产负债表\n单位:元 币种:人民币\n项目   2025 年 12 月 31 日   2026 年 1 月 1 日   调整数\n资产总计  90.00  91.00  1.00\n负债合计  40.00  41.00  1.00\n"
    def test_explicit_opening_appendix(self):
        self.assertEqual(extract(self.base+self.appendix,"sh.603108"),extract(self.base,"sh.603108"))
    def test_wrong_period_rejected(self):
        with self.assertRaises(ValueError):extract(self.base+self.appendix.replace("2026 年 1 月 1 日","2026 年 9 月 30 日"),"sh.603108")
    def test_unlabelled_duplicate_rejected(self):
        with self.assertRaises(ValueError):extract(self.base+self.appendix.replace("（三）2026 年起首次执行新会计准则或准则解释等涉及调整首次执行当年年初的财务报表","其他财务报表"),"sh.603108")
    def test_later_income_not_discarded(self):
        with self.assertRaises(ValueError):extract(self.base+self.appendix+"\n合并利润表\n单位:元\n营业收入  1.00  2.00","sh.603108")
if __name__=="__main__":unittest.main()
