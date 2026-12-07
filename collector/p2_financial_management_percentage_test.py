import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class PercentageManagement(unittest.TestCase):
    def sample(self,h):
        return "证券代码:603108 2026年第三季度报告\n合并资产负债表\n"+h+"\n四、季度财务报表\n"+statement("五、净利润    12.00    10.00")
    def test_observed_headers(self):
        for h in ("本报告期比期初增减\n项目 2026 年 9 月 30 日 2026 年 1 月 1 日\n(%)","本报告期比上年同期\n项目 2026年1-9月 2025年1-9月\n增减(%)","本报告期末比\n科目 2026年9月30日 2025年12月31日 说明\n上年度末增减"):
            with self.subTest(h=h):self.assertEqual(extract(self.sample(h),"sh.603108")["assets"],"100.00")
    def test_wrong_period(self):
        with self.assertRaises(ValueError):extract(self.sample("本报告期比上年同期\n项目 2026年7-9月 2025年7-9月\n增减(%)"),"sh.603108")
if __name__=="__main__":unittest.main()
