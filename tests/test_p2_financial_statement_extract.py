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
    def test_heading_typography(self):
        t=self.fixture().replace("1、合并资产负债表","（1）合并资产负债表").replace("2026年第三季度报告","2026年三季度报告")
        self.assertEqual(extract(t,"sh.600066")["assets"],"100.00")
    def test_adjacent_unit_metadata(self):
        t=self.fixture().replace("单位：元","单位：元  币种：人民币  审计类型：未经审计")
        self.assertEqual(extract(t,"sh.600066")["revenue"],"30.00")
    def test_mixed_unit(self):
        t=self.fixture().replace("单位：元","单位：元  单位：万元")
        with self.assertRaises(ValueError):extract(t,"sh.600066")
    def test_prefixed_revenue_and_annotated_profit(self):
        t=self.fixture().replace("营业收入 30.00","其中：营业收入 30.00").replace("五、净利润 5.00","四、净利润（净亏损以“－”号填列） 5.00")
        self.assertEqual(extract(t,"sh.600066")["net_profit"],"5.00")
    def test_revenue_total_not_substitute(self):
        with self.assertRaises(ValueError):extract(self.fixture().replace("营业收入 30.00","营业总收入 30.00"),"sh.600066")
    def test_split_label(self):
        t=self.fixture().replace("营业收入 30.00 20.00","营业收入\n  30.00 20.00")
        self.assertEqual(extract(t,"sh.600066")["revenue"],"30.00")
    def test_split_label_not_across_unrelated_line(self):
        t=self.fixture().replace("营业收入 30.00 20.00","营业收入\n其他说明\n  30.00 20.00")
        with self.assertRaises(ValueError):extract(t,"sh.600066")
    def test_shenzhen_cumulative(self):
        t=self.fixture().replace("合并利润表","合并年初到报告期末利润表").replace("合并现金流量表","合并年初到报告期末现金流量表")
        self.assertEqual(extract(t,"sh.600066")["revenue"],"30.00")
    def test_integer_yuan(self):
        t=self.fixture().replace("30.00 20.00","30 20")
        self.assertEqual(extract(t,"sh.600066")["revenue"],"30.00")
    def test_wrapped_profit(self):
        t=self.fixture().replace("五、净利润 5.00","五、净利润（净亏损以“-”号填\n列） 5.00")
        self.assertEqual(extract(t,"sh.600066")["net_profit"],"5.00")
