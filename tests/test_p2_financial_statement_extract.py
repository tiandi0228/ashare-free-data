import unittest
from collector.p2_financial_statement_extract import extract
class ExtractTests(unittest.TestCase):
    def fixture(self):
        return """600066 2026年第三季度报告
1、合并资产负债表
单位：元
资产总计 100.00 90.00
负债合计 50.00 45.00
2、合并利润表
单位：元
营业收入 30.00 20.00
五、净利润 5.00 3.00
3、合并现金流量表
单位：元
经营活动产生的现金流量净额 6.00 4.00
"""
    def test_extract(self):
        self.assertEqual(extract(self.fixture(),"sh.600066"),dict(revenue="30.00",prior_revenue="20.00",net_profit="5.00",prior_net_profit="3.00",operating_cash_flow="6.00",assets="100.00",liabilities="50.00"))
    def test_unit(self):
        with self.assertRaises(ValueError):extract(self.fixture().replace("单位：元","单位：万元"),"sh.600066")
    def test_duplicate(self):
        with self.assertRaises(ValueError):extract(self.fixture().replace("营业收入 30.00 20.00","营业收入 30.00 20.00\n营业收入 31.00 21.00"),"sh.600066")
    def test_identity(self):
        with self.assertRaises(ValueError):extract(self.fixture(),"sh.600067")
    def test_section(self):
        with self.assertRaises(ValueError):extract(self.fixture().replace("合并利润表","母公司利润表"),"sh.600066")
