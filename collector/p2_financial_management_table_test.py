import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class ManagementTable(unittest.TestCase):
    def setUp(self):
        self.base=statement("五、净利润    12.00    10.00")
        self.analysis="1.合并资产负债表\n项目  期末余额  期初余额  变动率  变动原因\n资产总计  999.00  888.00  12.50\n2.合并年初到报告期末利润表\n项目  本期发生额  上期发生额  变动率  变动原因\n3.合并年初到报告期末现金流量表\n项目  本期发生额  上期发生额  变动率  变动原因\n"
    def test_explicit_analysis(self):
        s="证券代码:603108 2026年第三季度报告\n"+self.analysis+"四、季度财务报表\n"+self.base
        self.assertEqual(extract(s,"sh.603108"),extract(self.base,"sh.603108"))
    def test_unverified_analysis_rejected(self):
        for prefix in (self.analysis.replace("变动原因","备注",1),self.analysis+"四、季度财务报表\n"):
            with self.subTest(prefix=prefix),self.assertRaises(ValueError):
                extract(prefix+"四、季度财务报表\n"+self.base,"sh.603108")
if __name__=="__main__":unittest.main()
