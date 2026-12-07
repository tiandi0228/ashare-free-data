import unittest
from collector.p2_financial_statement_extract import extract
def statement(row):
    return """证券代码:603108 2026年第三季度报告
合并资产负债表
单位:元
资产总计     100.00     90.00
负债合计     50.00     40.00
合并利润表
单位:元
营业收入     80.00     70.00
"""+row+"""
合并现金流量表
单位:元
经营活动产生的现金流量净额     20.00     10.00
"""
class ProfitLayout(unittest.TestCase):
    def test_observed_suffix(self):
        for row in ('五、净利润(净亏损以“－”号填    -147.00    -126.00\n列)', '五、净利润(净亏损“-”号填列)    -147.00    -126.00','五、净利润(净亏损以“-”列示)    -147.00    -126.00'):
            with self.subTest(row=row):
                v=extract(statement(row),"sh.603108")
                self.assertEqual((v["net_profit"],v["prior_net_profit"]),("-147.00","-126.00"))
    def test_reject_wrong_or_ambiguous_rows(self):
        for row in ('归属于母公司股东的净利润    1.00    2.00','五、净利润(净亏损以“-”号填    1.00    2.00\n错误)','五、净利润    1.00    2.00\n五、净利润    3.00    4.00','五、净利润    1.00    2.00    3.00'):
            with self.subTest(row=row),self.assertRaises(ValueError):
                extract(statement(row),"sh.603108")
if __name__=="__main__":unittest.main()
