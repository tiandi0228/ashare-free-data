import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class MultilineManagement(unittest.TestCase):
    def sample(self,header):
        return "证券代码:603108 2026年第三季度报告\n合并资产负债表\n"+header+"\n四、季度财务报表\n"+statement("五、净利润    12.00    10.00")
    def test_actual_headers(self):
        for h in ("资产 2026年9月30日 2025年12月31日 变动幅度 变动原因","报表项目 期末余额 年初余额 变动金额 变动幅度 备注","项目 本年累计 上年同期数 变动金额 增减幅度","变动幅\n项目 2026年1-9月 2025年1-9月 变动金额 变动原因\n度"):
            with self.subTest(h=h):
                self.assertEqual(extract(self.sample(h),"sh.603108")["assets"],"100.00")
    def test_missing_or_numeric_evidence(self):
        for h in ("项目 期末余额 期初余额 备注","项目 期末余额 期初余额\n资产总计 1.00 2.00 变动金额 变动幅度","变动幅\n项目 变动原因\n度"):
            with self.subTest(h=h),self.assertRaises(ValueError):extract(self.sample(h),"sh.603108")
if __name__=="__main__":unittest.main()
