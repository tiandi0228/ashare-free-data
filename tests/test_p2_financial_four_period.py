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



if __name__ == "__main__":
    unittest.main()
