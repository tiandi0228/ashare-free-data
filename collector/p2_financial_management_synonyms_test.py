import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class ManagementSynonyms(unittest.TestCase):
    def test_observed_variants(self):
        base=statement("五、净利润    12.00    10.00")
        for header in ("科目 期末余额 期初余额 变动率 变动原因","报表项目 期末余额 期初余额 变动比例 变动原因","期末余额 年初余额 变动比率 变动原因\n项目","项目 期末余额 期初余额 增减幅度 主要变动原因说明","项目 本报告期末 上年度末 变化率 原因分析","科目名称 期末余额 期初余额 波动金额 波动比例 变动原因"):
            with self.subTest(header=header):
                s="证券代码:603108 2026年第三季度报告\n(1)合并资产负债表\n"+header+"\n四、季度财务报表\n"+base
                self.assertEqual(extract(s,"sh.603108"),extract(base,"sh.603108"))
    def test_no_data_row_proof(self):
        base=statement("五、净利润    12.00    10.00")
        s="证券代码:603108 2026年第三季度报告\n合并资产负债表\n项目 期末余额 期初余额\n应收款项 1.00 2.00 变动幅度 变动原因\n四、季度财务报表\n"+base
        with self.assertRaises(ValueError):extract(s,"sh.603108")
if __name__=="__main__":unittest.main()
