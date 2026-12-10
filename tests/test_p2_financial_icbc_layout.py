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

    def test_identical_profit_and_cash_reconciliation(self):
        text=report().replace("合并利润表–按中国会计准则编制（续）","净利润  111,803  288,278  103,079  271,882\n合并利润表–按中国会计准则编制（续）").replace("本行现金流量表–按中国会计准则编制","经营活动产生的现金流量净额  5,000  4,000\n本行现金流量表–按中国会计准则编制")
        self.assertEqual(extract(text,"sh.601398"),extract(report(),"sh.601398"))
    def test_conflicting_profit_still_rejected(self):
        text=report().replace("合并利润表–按中国会计准则编制（续）","净利润  111,803  288,279  103,079  271,882\n合并利润表–按中国会计准则编制（续）")
        with self.assertRaisesRegex(ValueError,"row net_profit"):
            extract(text,"sh.601398")
    def test_conflicting_cash_still_rejected(self):
        text=report().replace("本行现金流量表–按中国会计准则编制","经营活动产生的现金流量净额  5,001  4,000\n本行现金流量表–按中国会计准则编制")
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(text,"sh.601398")

class PingAnRevenueTest(unittest.TestCase):
    def test_explicit_revenue_total(self):
        text="\n".join(["601318 2026年第三季度报告","合并资产负债表","单位:百万元","资产总计  200  180","负债合计  150  140","合并利润表","单位:百万元","2026年1-9月 2025年1-9月","一、营业收入","保险服务收入  100  90","营业收入合计  728,134  832,940","净利润  30  20","合并现金流量表","单位:百万元","经营活动产生的现金流量净额  5  4"])
        self.assertEqual(extract(text,"sh.601318")["revenue"],"728134000000.00")
        with self.assertRaisesRegex(ValueError,"row revenue"):
            extract(text.replace("601318","601319"),"sh.601319")

class StatementBoundaryTest(unittest.TestCase):
    def test_icbc_bare_parent_heading(self):
        t=report().replace("本行现金流量表–按中国会计准则编制","中国工商银行股份有限公司\n资产负债表–按中国会计准则编制\n2026年9月30日\n资产总计  900,000  800,000")
        self.assertEqual(extract(t,"sh.601398"),extract(report(),"sh.601398"))

    def test_icbc_unverified_bare_heading_rejected(self):
        t=report().replace("本行现金流量表–按中国会计准则编制","其他公司\n资产负债表–按中国会计准则编制\n2026年9月30日")
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(t,"sh.601398")

    def hunan(self):
        return "\n".join([
            "000722 2026年第三季度报告",
            "2、合并资产负债表","单位:元","项目 期末余额 期初余额 变动比例 变动原因",
            "资产总计  100  80  25%  原因",
            "3、合并年初到报告期末利润表","单位:元","项目 本期发生额 上期发生额 变动比例 原因",
            "营业收入  90  80  12.50%",
            "4、合并年初到报告期末现金流量表","单位:元","项目 本期发生额 上期发生额 变动比例 原因",
            "经营活动产生的现金流量净额  30  20  50%",
            "四、季度财务报表","(一) 财务报表",
            "1、合并资产负债表","编制单位:湖南能源集团发展股份有限公司","2026年09月30日","单位:元","项目 期末余额 期初余额",
            "资产总计  200  180","负债合计  150  140",
            "2、合并年初到报告期末利润表","单位:元","项目 本期发生额 上期发生额",
            "一、营业总收入  100  90","其中:营业收入  100  90","净利润  30  20",
            "3、合并年初到报告期末现金流量表","单位:元","项目 本期发生额 上期发生额",
            "经营活动产生的现金流量净额  50  40"])

    def test_hunan_explicit_analysis_headers(self):
        self.assertEqual(extract(self.hunan(),"sz.000722"),dict(revenue="100.00",prior_revenue="90.00",net_profit="30.00",prior_net_profit="20.00",operating_cash_flow="50.00",assets="200.00",liabilities="150.00"))

    def test_hunan_unverified_analysis_header(self):
        with self.assertRaisesRegex(ValueError,"duplicate consolidated section"):
            extract(self.hunan().replace("变动比例 原因","本期 上期"),"sz.000722")

class ICBCCompanyBoundaryTest(unittest.TestCase):
    def test_company_boundary_with_verified_issuer_and_period(self):
        t=report().replace("本行现金流量表–按中国会计准则编制", "中国工商银行股份有限公司\n公司资产负债表–按中国会计准则编制\n2026年9月30日\n资产总计  900,000  800,000\n中国工商银行股份有限公司\n公司现金流量表–按中国会计准则编制\n截至2026年9月30日止九个月期间")
        self.assertEqual(extract(t,"sh.601398"),extract(report(),"sh.601398"))
    def test_company_boundary_wrong_issuer_rejected(self):
        t=report().replace("本行现金流量表–按中国会计准则编制", "其他公司\n公司资产负债表–按中国会计准则编制\n2026年9月30日")
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(t,"sh.601398")
    def test_company_boundary_wrong_period_rejected(self):
        t=report().replace("本行现金流量表–按中国会计准则编制", "中国工商银行股份有限公司\n公司资产负债表–按中国会计准则编制\n2025年9月30日")
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(t,"sh.601398")
