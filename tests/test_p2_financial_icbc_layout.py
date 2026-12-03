"""Regression fixture based on observed ICBC Q3 A-share statement layout."""
import unittest
from collector.p2_financial_statement_extract import extract

def report():
    return "\n".join([
        "证券代码：601398 证券简称：工商银行",
        "中国工商银行股份有限公司",
        "二〇二六年第三季度报告",
        "（A 股）",
        "合并资产负债表–按中国会计准则编制",
        "2026年9月30日",
        "（除特别注明外，金额单位均为人民币百万元）",
        "2026年 2025年","9月30日 12月31日",
        "资产总计  200,000  180,000",
        "合并资产负债表–按中国会计准则编制（续）",
        "负债合计  150,000  140,000",
        "合并利润表–按中国会计准则编制",
        "截至2026年9月30日止九个月期间",
        "（除特别注明外，金额单位均为人民币百万元）",
        "2026年 2026年 2025年 2025年",
        "7至9月 1至9月 7至9月 1至9月",
        "营业收入  230,088  695,947  212,936  640,028",
        "合并利润表–按中国会计准则编制（续）",
        "本期净利润  111,803  288,278  103,079  271,882",
        "合并现金流量表–按中国会计准则编制",
        "截至2026年9月30日止九个月期间",
        "（除特别注明外，金额单位均为人民币百万元）",
        "2026年 2025年","1至9月 1至9月",
        "经营活动产生的现金流量净额  5,000  4,000",
        "本行现金流量表–按中国会计准则编制",
        "经营活动产生的现金流量净额  9,000  8,000",
    ])

class ICBCLayoutTest(unittest.TestCase):
    def test_cumulative_columns_and_continuation(self):
        self.assertEqual(extract(report(),"sh.601398"),dict(
            revenue="695947000000.00",prior_revenue="640028000000.00",
            net_profit="288278000000.00",prior_net_profit="271882000000.00",
            operating_cash_flow="5000000000.00",assets="200000000000.00",
            liabilities="150000000000.00"))
    def test_wrong_year(self):
        with self.assertRaisesRegex(ValueError,"wrong report identity"):
            extract(report().replace("二〇二六年","二〇二五年"),"sh.601398")
    def test_h_share_cover(self):
        with self.assertRaisesRegex(ValueError,"wrong report identity"):
            extract(report().replace("A 股","H 股"),"sh.601398")
    def test_wrong_issuer(self):
        with self.assertRaisesRegex(ValueError,"wrong report identity"):
            extract(report(),"sh.601318")
    def test_wrong_period_order(self):
        with self.assertRaisesRegex(ValueError,"row revenue"):
            extract(report().replace("7至9月 1至9月 7至9月 1至9月","1至9月 7至9月 1至9月 7至9月"),"sh.601398")
    def test_wrong_continuation(self):
        with self.assertRaisesRegex(ValueError,"unverified ICBC continuation"):
            extract(report().replace("合并资产负债表–按中国会计准则编制（续）","合并利润表–按中国会计准则编制（续）"),"sh.601398")
    def test_duplicate_revenue(self):
        with self.assertRaisesRegex(ValueError,"row revenue"):
            extract(report().replace("营业收入  230,088  695,947  212,936  640,028","营业收入  230,088  695,947  212,936  640,028\n营业收入  230,088  695,947  212,936  640,028"),"sh.601398")
