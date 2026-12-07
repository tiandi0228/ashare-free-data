import unittest
from collector.p2_financial_pdf_pilot import SOURCES,verify
class FinancialPilotTests(unittest.TestCase):
    def fixture(self):
        code,day,ident,name,rev,profit,cash,assets,debt=SOURCES[0]
        return "\n".join([code[3:]+" "+name+" 2026年第三季度报告","营业收入 "+" ".join(rev),"五、净利润 "+" ".join(profit),"经营活动产生的现金流量净额 "+cash,"资产总计 "+assets,"负债合计 "+debt])
    def test_exact(self):
        self.assertEqual(verify(self.fixture(),SOURCES[0])["revenue"],"25815871584.91")
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):verify(self.fixture().replace("600066","600067"),SOURCES[0])
    def test_wrong_value(self):
        with self.assertRaises(ValueError):verify(self.fixture().replace("3,207,993,641.99","3,207,993,641.98"),SOURCES[0])
    def test_wrong_row(self):
        with self.assertRaises(ValueError):verify(self.fixture().replace("五、净利润","其他收益"),SOURCES[0])
