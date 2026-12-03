"""Regression tests for explicitly ordered four-period income statements."""
import unittest

from collector.p2_financial_statement_extract import extract


def report(header, revenue="一、营业收入  32,483  31,283  103,100  100,668",
           profit="四、净利润  1,000  900  3,000  2,700"):
    return "\n".join([
        "000001 2026年第三季度报告",
        "合并资产负债表", "单位:人民币百万元",
        "资产总计  200,000  180,000",
        "负债合计  150,000  140,000",
        "合并利润表", "单位:人民币百万元", header,
        revenue, profit,
        "合并现金流量表", "单位:人民币百万元",
        "经营活动产生的现金流量净额  5,000  4,000",
    ])


class FourPeriodTest(unittest.TestCase):
    HEADER = "项目 2026年7-9月 2025年7-9月 2026年1-9月 2025年1-9月"

    def test_explicit_order(self):
        values = extract(report(self.HEADER), "sz.000001")
        self.assertEqual(values["revenue"], "103100000000.00")
        self.assertEqual(values["prior_revenue"], "100668000000.00")
        self.assertEqual(values["net_profit"], "3000000000.00")
        self.assertEqual(values["prior_net_profit"], "2700000000.00")

    def test_missing_header(self):
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(report("项目 本期 上期 累计 上年累计"), "sz.000001")

    def test_reversed_header(self):
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(report("项目 2025年7-9月 2026年7-9月 2025年1-9月 2026年1-9月"), "sz.000001")

    def test_two_values_under_four_columns(self):
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(report(self.HEADER, "一、营业收入  103,100  100,668"), "sz.000001")

    def test_parenthesis_amount_is_not_silently_positive(self):
        with self.assertRaisesRegex(ValueError, "row net_profit"):
            extract(report(self.HEADER, profit="四、净利润  1,000  900  (3,000)  2,700"), "sz.000001")

    def test_observed_closing_quote_profit_label(self):
        for label in ("五、净利润(净亏损以”-”号填列)",
                      "五、净利润(净亏损以“-”号填列)"):
            with self.subTest(label=label):
                values = extract(report(self.HEADER, profit=label+"  1,000  900  3,000  2,700"), "sz.000001")
                self.assertEqual(values["net_profit"], "3000000000.00")
                self.assertEqual(values["prior_net_profit"], "2700000000.00")

    def test_duplicate_consolidated_profit_is_rejected(self):
        profit = "五、净利润(净亏损以”-”号填列)  1,000  900  3,000  2,700"
        with self.assertRaisesRegex(ValueError, "row net_profit"):
            extract(report(self.HEADER, profit=profit+"\n"+profit), "sz.000001")

    def test_observed_split_period_header(self):
        header = "\n".join([
            "年初至报告期          上年年初至报告期",
            "本期金额           上期金额",
            "项目 (7-9 月)        (7-9 月)",
            "期末金额             期末金额",
            "(1-9 月)          (1-9 月)",
        ])
        values = extract(report(header), "sz.000001")
        self.assertEqual(values["revenue"], "103100000000.00")
        self.assertEqual(values["prior_revenue"], "100668000000.00")
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(report(header.replace("年初至报告期          上年年初至报告期",
                                          "上年年初至报告期          年初至报告期")), "sz.000001")




def mixed_report(owners="本集团 本行", balance_dates="2026年9月30日 2025年12月31日",
                 income_dates="2026年1-9月 2025年1-9月",
                 revenue="营业收入  103,100  100,668  900,000  800,000"):
    return "\n".join([
        "601169 2026年第三季度报告",
        "合并及银行资产负债表", "单位:人民币百万元", owners,
        balance_dates+" "+balance_dates,
        "资产总计  200,000  180,000  900,000  800,000",
        "负债合计  150,000  140,000  700,000  600,000",
        "合并及银行利润表", "单位:人民币百万元", owners,
        income_dates+" "+income_dates, revenue,
        "五、净利润  3,000  2,700  9,000  8,000",
        "合并及银行现金流量表", "单位:人民币百万元", owners,
        income_dates+" "+income_dates,
        "经营活动产生的现金流量净额  5,000  4,000  9,000  8,000",
    ])


class MixedStatementTest(unittest.TestCase):
    def test_group_pair_not_parent_pair(self):
        self.assertEqual(extract(mixed_report(), "sh.601169"), dict(
            revenue="103100000000.00", prior_revenue="100668000000.00",
            net_profit="3000000000.00", prior_net_profit="2700000000.00",
            operating_cash_flow="5000000000.00", assets="200000000000.00",
            liabilities="150000000000.00"))

    def test_reversed_owners_rejected(self):
        with self.assertRaisesRegex(ValueError, "unverified mixed statement columns"):
            extract(mixed_report(owners="本行 本集团"), "sh.601169")

    def test_reversed_period_rejected(self):
        with self.assertRaisesRegex(ValueError, "unverified mixed statement columns"):
            extract(mixed_report(income_dates="2025年1-9月 2026年1-9月"), "sh.601169")

    def test_incomplete_amounts_rejected(self):
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(mixed_report(revenue="营业收入  103,100  100,668"), "sh.601169")

    def test_ambiguous_negative_amount_rejected(self):
        with self.assertRaisesRegex(ValueError, "row revenue"):
            extract(mixed_report(revenue="营业收入  (103,100)  100,668  900,000  800,000"), "sh.601169")


if __name__ == "__main__":
    unittest.main()
