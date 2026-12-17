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



class SplitIncomeOrderTest(unittest.TestCase):
    def test_three_explicit_period_orders(self):
        cases = [
            ("截至9月30日止3个月 截至9月30日止9个月\n2026年 2025年 2026年 2025年",
             "10  9  30  29", "1  2  3  4"),
            ("截至9月30日止 截至9月30日止\n项目 1-9月期间 7-9月期间\n2026年 2025年 2026年 2025年",
             "30  29  10  9", "3  4  1  2"),
            ("本期金额 上期金额\n项目\n7-9月 1-9月 7-9月 1-9月",
             "10  30  9  29", "1  3  2  4"),
        ]
        for header, amounts, profits in cases:
            with self.subTest(header=header):
                result = extract(report(header, revenue="一、营业收入  "+amounts,
                                        profit="五、净利润  "+profits), "sz.000001")
                self.assertEqual(result["revenue"], "30000000.00")
                self.assertEqual(result["prior_revenue"], "29000000.00")
                self.assertEqual(result["net_profit"], "3000000.00")
                self.assertEqual(result["prior_net_profit"], "4000000.00")

    def test_conflicting_split_orders(self):
        header = ("截至9月30日止3个月 截至9月30日止9个月\n"
                  "2026年 2025年 2026年 2025年\n"
                  "本期金额 上期金额\n项目\n7-9月 1-9月 7-9月 1-9月")
        with self.assertRaisesRegex(ValueError, "conflicting income period headers"):
            extract(report(header), "sz.000001")

    def test_interleaved_total_revenue_fallback(self):
        header = "本期金额 上期金额\n项目\n7-9月 1-9月 7-9月 1-9月"
        result = extract(report(header, revenue="一、营业总收入  10  30  9  29",
                                profit="五、净利润  1  3  2  4"), "sz.000001")
        self.assertEqual(result["revenue"], "30000000.00")
        self.assertEqual(result["prior_revenue"], "29000000.00")



class SignedProfitTest(unittest.TestCase):
    def two_column(self, profit):
        return report("项目 2026年1-9月 2025年1-9月",
                      revenue="营业收入  100  90", profit=profit)

    def test_parenthesized_loss(self):
        for label in ("五、净利润(净亏损以“()”号填列)",
                      "五、净利润(净亏损以“-”号填列)"):
            with self.subTest(label=label):
                result=extract(self.two_column(label+"  (3,945)  (1,924)"), "sz.000001")
                self.assertEqual(result["net_profit"], "-3945000000.00")
                self.assertEqual(result["prior_net_profit"], "-1924000000.00")

    def test_long_dash_label(self):
        result=extract(self.two_column("五、净利润(净亏损以“—”号填列)  17  15"), "sz.000001")
        self.assertEqual(result["net_profit"], "17000000.00")

    def test_unbalanced_parenthesis_rejected(self):
        with self.assertRaisesRegex(ValueError, "row net_profit"):
            extract(self.two_column("五、净利润  (3,945  1,924"), "sz.000001")

    def test_mixed_signs(self):
        result=extract(self.two_column("五、净利润  (3,945)  1,924"), "sz.000001")
        self.assertEqual(result["net_profit"], "-3945000000.00")
        self.assertEqual(result["prior_net_profit"], "1924000000.00")


class ZheshangCashTest(unittest.TestCase):
    def sample(self):
        return mixed_report().replace("601169 2026", "601916 2026").replace(
            "经营活动产生的现金流量净额  5,000  4,000  9,000  8,000",
            "经营活动现金流入小计  459,109  224,686  453,810  215,322\n"
            "经营活动现金流出小计  (368,220)  (258,041)  (371,599)  (267,916)\n"
            "经营活动产生 / (使用) 的\n"
            "现金流量净额  90,889  (33,355)  82,211  (52,594)")

    def test_split_label_reconciles_four_columns(self):
        self.assertEqual(extract(self.sample(), "sh.601916")["operating_cash_flow"], "90889000000.00")

    def test_wrong_group_net_rejected(self):
        with self.assertRaisesRegex(ValueError, "row operating_cash_flow"):
            extract(self.sample().replace("90,889", "90,888"), "sh.601916")

    def test_wrong_bank_net_rejected(self):
        with self.assertRaisesRegex(ValueError, "row operating_cash_flow"):
            extract(self.sample().replace("82,211", "82,210"), "sh.601916")

    def test_missing_negative_sign_rejected(self):
        with self.assertRaisesRegex(ValueError, "row operating_cash_flow"):
            extract(self.sample().replace("(33,355)", "33,355"), "sh.601916")

    def test_duplicate_subtotal_rejected(self):
        row="经营活动现金流入小计  459,109  224,686  453,810  215,322"
        with self.assertRaisesRegex(ValueError, "row operating_cash_flow"):
            extract(self.sample().replace(row, row+"\n"+row), "sh.601916")

    def test_wrong_label_rejected(self):
        with self.assertRaisesRegex(ValueError, "row operating_cash_flow"):
            extract(self.sample().replace("经营活动产生 / (使用) 的", "投资活动产生 / (使用) 的"), "sh.601916")


class NingboIncomeBoundaryTest(unittest.TestCase):
    def sample(self):
        return report(FourPeriodTest.HEADER, revenue="一、营业收入  19,762  17,816  61,212  54,976").replace(
            "000001 2026", "002142 2026").replace(
            "合并现金流量表",
            "宁波银行股份有限公司 2026 年第三季度财务报表\n\n"
            "利润表\n"
            "编制单位:宁波银行股份有限公司 (未经审计) 金额单位:人民币百万元\n"
            "项目 2026 年 7-9 月 2025 年 7-9 月 2026 年 1-9 月 2025 年 1-9 月\n"
            "一、营业收入  15,984  14,003  49,816  44,658\n"
            "合并现金流量表")

    def test_group_revenue_not_standalone(self):
        result=extract(self.sample(),"sz.002142")
        self.assertEqual(result["revenue"],"61212000000.00")
        self.assertEqual(result["prior_revenue"],"54976000000.00")

    def test_wrong_boundary_evidence_rejected(self):
        for old,new in (("编制单位:宁波银行","编制单位:其他银行"),
                        ("2026 年第三季度财务报表","2025 年第三季度财务报表"),
                        ("2026 年 7-9 月 2025 年 7-9 月","2025 年 7-9 月 2026 年 7-9 月")):
            with self.subTest(old=old):
                with self.assertRaisesRegex(ValueError,"row revenue"):
                    extract(self.sample().replace(old,new),"sz.002142")


class NingboMixedBoundaryTest(unittest.TestCase):
    def sample(self):
        t=NingboIncomeBoundaryTest().sample()
        issuer="编制单位:宁波银行股份有限公司 (未经审计) 金额单位:人民币百万元"
        return t.replace("合并资产负债表\n单位:人民币百万元",
            "合并及银行资产负债表\n"+issuer+"\n合并 银行\n项目\n2026年9月30日 2025年12月31日 2026年9月30日 2025年12月31日").replace(
            "资产总计  200,000  180,000","资产总计  200,000  180,000  900,000  800,000").replace(
            "负债合计  150,000  140,000","负债合计  150,000  140,000  700,000  600,000").replace(
            "合并现金流量表\n单位:人民币百万元",
            "合并及银行现金流量表\n"+issuer+"\n合并 银行\n项目\n2026年1-9月 2025年1-9月 2026年1-9月 2025年1-9月").replace(
            "经营活动产生的现金流量净额  5,000  4,000","经营活动产生的现金流量净额  5,000  4,000  9,000  8,000")

    def test_verified_group_columns(self):
        v=extract(self.sample(),"sz.002142")
        self.assertEqual((v["assets"],v["liabilities"],v["operating_cash_flow"]),("200000000000.00","150000000000.00","5000000000.00"))

    def test_reversed_ownership_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(self.sample().replace("合并 银行","银行 合并"),"sz.002142")

    def test_wrong_dates_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(self.sample().replace("2026年9月30日 2025年12月31日","2025年9月30日 2026年12月31日"),"sz.002142")


class ChinaLifeMixedPageTest(unittest.TestCase):
    def sample(self):
        unit="(除特别注明外,金额单位为人民币百万元)"
        owners="本集团 本集团 本公司 本公司"
        balance="2026年9月30日 2025年12月31日 2026年9月30日 2025年12月31日"
        flow="2026年1-9月 2025年1-9月 2026年1-9月 2025年1-9月"
        return "\n".join([
            "601628 中国人寿保险股份有限公司 2026年第三季度报告",
            "2026年9月30日资产负债表(未经审计)",unit,balance,"资产",owners,
            "资产总计  200  180  900  800",
            "2026年9月30日资产负债表(未经审计)(续)",unit,balance,"负债及股东权益",owners,
            "负债合计  150  140  700  600",
            "2026年三季度利润表(未经审计)",unit,"项目 "+flow,owners,
            "营业收入  367,812  537,895  361,972  529,131",
            "净利润  30  20  90  80",
            "2026年三季度现金流量表(未经审计)",unit,flow,"项目",owners,
            "经营活动产生的现金流量净额  50  40  90  80"])

    def test_group_columns_and_verified_continuation(self):
        v=extract(self.sample(),"sh.601628")
        self.assertEqual(v["revenue"],"367812000000.00")
        self.assertEqual(v["prior_revenue"],"537895000000.00")
        self.assertEqual(v["liabilities"],"150000000.00")
        self.assertEqual(v["operating_cash_flow"],"50000000.00")

    def test_reversed_owners_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(self.sample().replace("本集团 本集团 本公司 本公司","本公司 本公司 本集团 本集团"),"sh.601628")

    def test_invalid_continuation_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(self.sample().replace("负债及股东权益\n本集团 本集团 本公司 本公司","负债及股东权益\n本公司 本公司 本集团 本集团"),"sh.601628")

    def test_wrong_year_columns_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(self.sample().replace("2026年1-9月 2025年1-9月","2025年1-9月 2026年1-9月"),"sh.601628")


class BocomMixedPageTest(unittest.TestCase):
    def sample(self):
        issuer="交通银行股份有限公司"
        unit="(除特别注明外,金额单位为人民币百万元)"
        period="2026年1月1日至9月30日止期间"
        years="2026年 2025年 2026年 2025年"
        balance=[ "2026年9月30日",unit,"本集团 本行",years,"9月30日 12月31日 9月30日 12月31日"]
        income=[period,unit,"本集团","7月1日至9月30日止3个月期间 1月1日至9月30日止9个月期间",years]
        cash=[period,unit,"本集团 本行","2026年1月1日至 2025年1月1日至 2026年1月1日至 2025年1月1日至","9月30日止期间 "*4]
        return "\n".join([
            "601328 交通银行股份有限公司 2026年第三季度报告",
            issuer,"合并资产负债表和资产负债表",*balance,
            "资产总计  200  180  900  800",
            issuer,"合并资产负债表和资产负债表(续)",*balance,
            "负债合计  150  140  700  600",
            issuer,"合并利润表",*income,
            "营业收入  10  9  30  29",
            issuer,"合并利润表(续)",*income,
            "净利润  1  2  3  4",
            issuer,"利润表",*income[:2],"本行",*income[3:],
            "营业收入  50  49  80  79","净利润  9  8  7  6",
            issuer,"合并现金流量表和现金流量表",*cash,
            "经营活动产生的现金流量净额  5  4  9  8"])

    def test_group_columns_and_continuation(self):
        self.assertEqual(extract(self.sample(),"sh.601328"),dict(
            revenue="30000000.00",prior_revenue="29000000.00",
            net_profit="3000000.00",prior_net_profit="4000000.00",
            operating_cash_flow="5000000.00",assets="200000000.00",liabilities="150000000.00"))

    def test_reversed_ownership_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified BOCOM statement header"):
            extract(self.sample().replace("本集团 本行","本行 本集团"),"sh.601328")

    def test_unverified_continuation_rejected(self):
        t=self.sample().replace("合并资产负债表和资产负债表(续)","合并现金流量表和现金流量表(续)")
        with self.assertRaisesRegex(ValueError,"unverified BOCOM"):
            extract(t,"sh.601328")

    def test_wrong_period_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified BOCOM statement header"):
            extract(self.sample().replace("2026年 2025年 2026年 2025年","2025年 2026年 2025年 2026年"),"sh.601328")


    def wrapped_cash_sample(self):
        text=self.sample().replace(
            "经营活动产生的现金流量净额  5  4  9  8",
            "经营活动现金流入小计  1,473,453  1,198,431  1,405,613  1,114,180")
        header=text[text.index("交通银行股份有限公司\n合并现金流量表和现金流量表"):]
        header=header.rsplit("\n",1)[0].replace("合并现金流量表和现金流量表",
                                                "合并现金流量表和现金流量表(续)")
        return "\n".join([text,header,
            "经营活动现金流出小计  (1,260,822)  (1,066,974)  (1,228,546)  (1,002,214)",
            "经营活动产生 / (使用) 的",
            "现金流量净额  212,631  131,457  177,067  111,966",
            header,"二、投资活动产生的现金流量:",
            "投资活动产生 / (使用) 的","现金流量净额  77  78  79  80",
            header,"三、筹资活动产生的现金流量:",
            "筹资活动产生 / (使用) 的","现金流量净额  87  88  89  90"])

    def test_split_operating_cash_across_verified_continuations(self):
        self.assertEqual(extract(self.wrapped_cash_sample(),"sh.601328"),dict(
            revenue="30000000.00",prior_revenue="29000000.00",
            net_profit="3000000.00",prior_net_profit="4000000.00",
            operating_cash_flow="212631000000.00",assets="200000000.00",liabilities="150000000.00"))

    def test_split_cash_rejects_non_reconciling_bank_column(self):
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(self.wrapped_cash_sample().replace("177,067","177,068"),"sh.601328")

    def test_split_cash_rejects_missing_operating_prefix(self):
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(self.wrapped_cash_sample().replace("经营活动产生 / (使用) 的","投资活动产生 / (使用) 的"),"sh.601328")

    def test_split_cash_rejects_duplicate_operating_subtotal(self):
        row="经营活动现金流入小计  1,473,453  1,198,431  1,405,613  1,114,180"
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(self.wrapped_cash_sample().replace(row,row+"\n"+row), "sh.601328")

    def test_split_cash_rejects_bad_continuation_owner_order(self):
        text=self.wrapped_cash_sample()
        i=text.index("合并现金流量表和现金流量表(续)")
        changed=text[:i]+text[i:].replace("本集团 本行","本行 本集团",1)
        with self.assertRaisesRegex(ValueError,"unverified BOCOM statement header"):
            extract(changed,"sh.601328")

    def test_split_cash_rejects_operating_label_in_investing_block(self):
        original=self.wrapped_cash_sample()
        changed=original.replace("经营活动产生 / (使用) 的","二、投资活动产生的现金流量:\n经营活动产生 / (使用) 的",1)
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(changed,"sh.601328")


class LiabilityWrapTest(unittest.TestCase):
    def sample(self):
        return report(FourPeriodTest.HEADER).replace("000001 2026","600874 2026").replace(
            "负债合计  150,000  140,000",
            "流动负债合计  40.00  30.00\n非流动负债合计  60.00  70.00\n  100.00  100.00\n负债合计")

    def test_verified_both_periods(self):
        self.assertEqual(extract(self.sample(),"sh.600874")["liabilities"],"100000000.00")

    def test_wrong_prior_total(self):
        with self.assertRaisesRegex(ValueError,"row liabilities"):
            extract(self.sample().replace("100.00  100.00","100.00  101.00"),"sh.600874")

    def test_duplicate_subtotal(self):
        with self.assertRaisesRegex(ValueError,"row liabilities"):
            extract(self.sample().replace("流动负债合计  40.00  30.00","流动负债合计  40.00  30.00\n流动负债合计  40.00  30.00"),"sh.600874")

    def test_other_issuer_not_admitted(self):
        with self.assertRaisesRegex(ValueError,"row liabilities"):
            extract(self.sample().replace("600874 2026","000001 2026"),"sz.000001")




class BankRevenueScopeTest(unittest.TestCase):
    def cmb(self):
        header=("截至 9 月 30 日止  截至 9 月 30 日止\n"
                "项目 1-9 月期间 7-9 月期间\n2026 年 2025 年 2026 年 2025 年")
        revenue=("营业收入\n"
                 "净利息收入  169,379  160,042  57,357  53,957\n"
                 "净手续费及佣金收入  58,614  56,202  18,759  17,078\n"
                 "其他净收入小计  36,859  35,176  10,555  10,416\n"
                 "营业收入合计  264,852  251,420  86,671  81,451")
        return report(header,revenue).replace("000001 2026","600036 2026").replace(
            "合并利润表","未经审计合并利润表")

    def test_cmb_explicit_cumulative_and_all_subtotals(self):
        v=extract(self.cmb(),"sh.600036")
        self.assertEqual((v["revenue"],v["prior_revenue"]),("264852000000.00","251420000000.00"))
        for old,new in (("81,451","81,452"),("1-9 月期间 7-9 月期间","7-9 月期间 1-9 月期间"),
                        ("其他净收入小计","其他收入"),("86,671","86,670")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row revenue"):
                extract(self.cmb().replace(old,new),"sh.600036")

    def abc(self):
        issuer="中国农业银行股份有限公司"
        unit="(除另有注明外,金额单位均为人民币百万元)"
        period="2026 年 1 月 1 日至 9 月 30 日止期间"
        years="2026 年 2025 年 2026 年 2025 年"
        bh=["2026 年 9 月 30 日",unit,"本集团 本行",years,"9 月 30 日 12 月 31 日 9 月 30 日 12 月 31 日"]
        ih=[period,unit,"截至 9 月 30 日止 3 个月 截至 9 月 30 日止 9 个月",years]
        ch=[period,unit,"本集团 本行","截至 9 月 30 日止 9 个月 截至 9 月 30 日止 9 个月",years]
        return "\n".join(["601288 2026年第三季度报告",issuer,"合并及银行资产负债表",*bh,
            "资产总计  200  180  900  800",issuer,"合并及银行资产负债表 (续)",*bh,
            "负债合计  150  140  700  600",issuer,"合并利润表",*ih,
            "一、营业收入  207,941  180,939  618,812  550,876","净利润  1  2  3  4",
            issuer,"合并利润表 (续)",*ih,"六、其他综合收益的税后净额",
            issuer,"银行利润表",*ih,"一、营业收入  190,826  171,718  585,983  530,187","净利润  9  8  7  6",
            issuer,"银行利润表 (续)",*ih,"六、其他综合收益的税后净额",
            issuer,"合并及银行现金流量表",*ch,"经营活动产生的现金流量净额  5  4  9  8",
            issuer,"合并及银行现金流量表 (续)",*ch,"二、投资活动产生的现金流量"])

    def test_abc_standalone_boundary(self):
        v=extract(self.abc(),"sh.601288")
        self.assertEqual((v["revenue"],v["prior_revenue"]),("618812000000.00","550876000000.00"))
        self.assertEqual((v["assets"],v["liabilities"],v["operating_cash_flow"]),("200000000.00","150000000.00","5000000.00"))
        for old,new in (("中国农业银行股份有限公司\\n银行利润表","其他银行股份有限公司\\n银行利润表"),
                        ("银行利润表\\n2026 年","银行利润表\\n2025 年")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"ABC bank income boundary"):
                extract(self.abc().replace(old.replace("\\n","\n"),new.replace("\\n","\n")),"sh.601288")

    def test_abc_invalid_continuation(self):
        text=self.abc()
        i=text.index("合并及银行资产负债表 (续)")
        for old,new in (("本集团 本行","本行 本集团"),("2026 年 2025 年","2025 年 2026 年")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"ABC statement header"):
                extract(text[:i]+text[i:].replace(old,new,1),"sh.601288")

    def test_cmb_verified_comprehensive_profit_repeat(self):
        original=self.cmb()
        profit=("利润总额  137,389  135,089  46,652  46,183\n"
                "减:所得税费用  (20,237)  (20,552)  (6,419)  (7,051)\n"
                "净利润  117,152  114,537  40,233  39,132\n归属于:\n"
                "本行股东的净利润  116,476  113,772  40,031  38,842\n"
                "未经审计合并综合收益表\n截至 9 月 30 日止 截至 9 月 30 日止\n"
                "项目 1-9 月期间 7-9 月期间\n2026 年 2025 年 2026 年 2025 年\n"
                "净利润  117,152  114,537  40,233  39,132\n其他综合收益税后净额")
        text=original.replace("四、净利润  1,000  900  3,000  2,700",profit)
        self.assertEqual(extract(text,"sh.600036")["net_profit"],"117152000000.00")
        for old,new in (("39,132\n其他综合收益","39,131\n其他综合收益"),
                        ("(20,237)","(20,238)"),("其他综合收益税后净额","其他收益"),
                        ("归属于:","其他项目:")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(text.replace(old,new),"sh.600036")

    def test_jiangyin_signed_cash_reconciles_both_periods(self):
        text=report("项目 本期金额 上期金额","一、营业总收入  3,381,031  3,203,813","净利润  30  20").replace(
            "000001 2026","002807 2026").replace("合并利润表\n单位:人民币百万元",
            "合并利润表 2026 年 1-9 月\n(除特别注明外,金额单位均为人民币千元)").replace(
            "合并现金流量表\n单位:人民币百万元","合并现金流量表 2026 年 1-9 月\n"
            "(除特别注明外,金额单位均为人民币千元)\n项目 本期金额 上期金额").replace(
            "经营活动产生的现金流量净额  5,000  4,000",
            "经营活动现金流入小计  18,594,288  12,494,474\n"
            "经营活动现金流出小计  7,954,799  15,905,187\n"
            "经营活动产生的现金流量净额  10,639,489  (3,410,713)")
        self.assertEqual(extract(text,"sz.002807")["operating_cash_flow"],"10639489000.00")
        for old,new in (("(3,410,713)","3,410,713"),("12,494,474","12,494,475"),
                        ("经营活动现金流入小计","投资活动现金流入小计"),("15,905,187","15,905,188")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
                extract(text.replace(old,new),"sz.002807")

    def test_picc_dated_total(self):
        text=report("截至 2026 年 9 月 截至 2025 年 9 月\n30 日止九个月期间 30 日止九个月期间",
            "一、营业总收入  511,995  520,990","净利润  30  20").replace("000001 2026","601319 2026").replace(
            "合并利润表\n单位:人民币百万元","(二)2026 年 1-9 月和 2025 年 1-9 月的合并利润表\n"
            "(除另有注明外,金额单位均为人民币百万元)")
        v=extract(text,"sh.601319")
        self.assertEqual((v["revenue"],v["prior_revenue"]),("511995000000.00","520990000000.00"))
        with self.assertRaisesRegex(ValueError,"row revenue"):
            extract(text.replace("30 日止九个月期间","30 日止三个月期间"),"sh.601319")

    def test_jiangyin_dated_income(self):
        text=report("项目 本期金额 上期金额","一、营业总收入  3,381,031  3,203,813","净利润  30  20").replace(
            "000001 2026","002807 2026").replace("合并利润表\n单位:人民币百万元",
            "合并利润表 2026 年 1-9 月\n(除特别注明外,金额单位均为人民币千元)")
        self.assertEqual(extract(text,"sz.002807")["revenue"],"3381031000.00")
        with self.assertRaisesRegex(ValueError,"row revenue"):
            extract(text.replace("项目 本期金额 上期金额","项目 上期金额 本期金额"),"sz.002807")

    def test_zhangjiagang_total_verified_by_summary(self):
        text=report("项目 本期发生额 上期发生额","一、营业总收入  3,472,576,261.54  3,675,518,339.46",
                    "净利润  30  20").replace("000001 2026","002839 2026").replace(
            "合并利润表\n单位:人民币百万元","2、合并利润表(未经审计)\n"
            "编制单位:江苏张家港农村商业银行股份有限公司\n单位:人民币元")
        summary=("本报告期 本报告期比上年同 年初至报告期末 年初至报告期末比\n项目\n"
                 "(7-9 月) 期增减 (1-9 月) 上年同期增减\n"
                 "营业收入  1,003,287,400.78  -6.28%  3,472,576,261.54  -5.52%\n")
        text=text.replace("合并资产负债表",summary+"合并资产负债表",1)
        v=extract(text,"sz.002839")
        self.assertEqual(v["revenue"],"3472576261.54")
        for old,new in (("-5.52%","-5.53%"),("3,675,518,339.46","3,775,518,339.46"),
                        ("江苏张家港农村商业银行股份有限公司","其他银行")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row revenue"):
                extract(text.replace(old,new),"sz.002839")

    def test_zhengzhou_verified_mixed_income_total(self):
        text=mixed_report().replace("601169 2026","002936 2026").replace(
            "合并及银行利润表\n单位:人民币百万元\n本集团 本行\n2026年1-9月 2025年1-9月 2026年1-9月 2025年1-9月",
            "合并利润表和利润表\n截至 2026 年 9 月 30 日止 9 个月期间\n"
            "(除特别注明外,金额单位为人民币千元)\n本集团 本行\n"
            "自 2026 年 1 月 自 2025 年 1 月 自 2026 年 1 月 自 2025 年 1 月\n"
            "1 日至 2026 年 1 日至 2025 年 1 日至 2026 年 1 日至 2025 年\n"+
            ("9 月 30 日止 "*4)+"\n"+("9 个月期间 "*4)).replace(
            "营业收入  103,100  100,668  900,000  800,000",
            "营业收入合计  9,700,876  9,394,732  8,711,318  8,383,099")
        v=extract(text,"sz.002936")
        self.assertEqual((v["revenue"],v["prior_revenue"]),("9700876000.00","9394732000.00"))
        with self.assertRaisesRegex(ValueError,"unverified mixed statement columns"):
            extract(text.replace("本集团 本行","本行 本集团"),"sz.002936")



class BalanceTotalEvidenceTest(unittest.TestCase):
    def doc(self,code,balance):
        text=report("项目 2026年1-9月 2025年1-9月","营业收入  100  90","净利润  30  20")
        start=text.index("合并资产负债表")
        end=text.index("合并利润表")
        return text[:start].replace("000001 2026",code+" 2026")+balance+"\n"+text[end:]

    def test_cmb_balance_totals_and_continuation(self):
        h="(除特别注明外,货币单位均以人民币百万元列示)\n项目 2026 年 9 月 30 日 2025 年 12 月 31 日"
        text=self.doc("600036","未经审计合并资产负债表\n"+h+"\n资产\n资产合计  13,760,456  13,070,523\n"
            "未经审计合并资产负债表(续)\n"+h+"\n负债\n负债合计  12,369,990  11,789,624\n"
            "股东权益合计  1,390,466  1,280,899\n负债及股东权益总计  13,760,456  13,070,523")
        self.assertEqual(extract(text,"sh.600036")["assets"],"13760456000000.00")
        for old,new in (("1,280,899","1,280,898"),("2025 年 12 月 31 日","2024 年 12 月 31 日"),
                        ("负债及股东权益总计","其他总计")):
            with self.subTest(old=old),self.assertRaises(ValueError):
                extract(text.replace(old,new),"sh.600036")

    def test_guiyang_four_columns_reconciled(self):
        text=self.doc("601997","合并及母公司资产负债表\n贵阳银行股份有限公司\n单位:人民币千元\n本集团 本行\n"
            "2026年9月30日 2025年12月31日 2026年9月30日 2025年12月31日\n"
            "资产合计  773,407,707  743,461,942  730,491,929  700,178,500\n"
            "负债合计  698,779,309  671,893,545  660,875,920  633,321,498\n"
            "股东权益合计  74,628,398  71,568,397  69,616,009  66,857,002\n"
            "负债及股东权益总计  773,407,707  743,461,942  730,491,929  700,178,500")
        self.assertEqual(extract(text,"sh.601997")["assets"],"773407707000.00")
        for old,new in (("本集团 本行","本行 本集团"),("66,857,002","66,857,003")):
            with self.subTest(old=old),self.assertRaises(ValueError):
                extract(text.replace(old,new),"sh.601997")

    def test_suzhou_liability_alias(self):
        text=self.doc("002966","1、合并资产负债表\n编制单位:苏州银行股份有限公司\n单位:人民币元\n"
            "2026 年 9 月 30 日 2025 年 12 月 31 日\n项目\n"
            "资产总计  881,503,358,765  789,421,324,001\n"
            "负债总计  813,731,959,277  726,073,311,033\n"
            "股东权益合计  67,771,399,488  63,348,012,968")
        self.assertEqual(extract(text,"sz.002966")["liabilities"],"813731959277.00")
        with self.assertRaisesRegex(ValueError,"row assets"):
            extract(text.replace("63,348,012,968","63,348,012,969"),"sz.002966")

    def test_baiyin_trailing_zero_verified_by_subtotals_and_summary(self):
        text=self.doc("601212","合并资产负债表\n2026 年 9 月 30 日\n编制单位:白银有色集团股份有限公司\n"
            "单位:元 币种:人民币 审计类型:未经审计\n项目 2026 年 9 月 30 日 2025 年 12 月 31 日\n"
            "流动资产合计  38,920,350,077.26  34,014,214,393.52\n"
            "非流动资产合计  21,847,091,002.46  22,245,843,828.58\n"
            "资产总计  60,767,441,079.72  56,260,058,222.1\n"
            "负债合计  41,342,945,053.39  38,770,784,991.72")
        text=text.replace("合并资产负债表","总资产  60,767,441,079.72  56,260,058,222.10  8.01\n合并资产负债表",1)
        self.assertEqual(extract(text,"sh.601212")["assets"],"60767441079.72")
        for old,new in (("8.01","8.02"),("22,245,843,828.58","22,245,843,828.59"),("56,260,058,222.1\n","56,260,058,222.2\n")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row assets"):
                extract(text.replace(old,new),"sh.601212")

    def test_shaoneng_two_panel_balances(self):
        text=self.doc("000601","合并资产负债表\n编制单位:广东韶能集团股份有限公司  单位:元  币种:人民币\n"
            "项目  2026-9-30  2025-12-31  项目  2026-9-30  2025-12-31\n流动资产:  流动负债:\n"
            "流动资产合计  4,061,111,720.37  3,680,758,137.81  流动负债合计  2,480,847,868.42  2,969,504,917.43\n"
            "在建工程  86,680,086.27  40,873,735.27  非流动负债合计  5,699,406,512.67  5,468,452,911.76\n"
            "生产性生物资产  -  -  负债合计  8,180,254,381.09  8,437,957,829.19\n"
            "非流动资产合计  8,769,869,455.67  9,115,617,483.36  未分配利润  786,707,894.34  576,820,109.05\n"
            +" "*53+"股东权益合计  4,650,726,794.95  4,358,417,791.98\n"
            "资产总计  12,830,981,176.04  12,796,375,621.17  负债和股东权益总计  12,830,981,176.04  12,796,375,621.17")
        v=extract(text,"sz.000601")
        self.assertEqual((v["assets"],v["liabilities"]),("12830981176.04","8180254381.09"))
        for old,new in (("5,699,406,512.67","5,699,406,512.68"),("4,358,417,791.98","4,358,417,791.99"),
                        ("流动资产合计","流动负债合计"),("项目  2026-9-30  2025-12-31","项目  2025-12-31  2026-9-30")):
            with self.subTest(old=old),self.assertRaises(ValueError):
                extract(text.replace(old,new),"sz.000601")


class SplitProfitEvidenceTest(unittest.TestCase):
    def original(self, code, issuer, unit, rows):
        return "\n".join([
            code[-6:]+" 2026年第三季度报告",
            "合并资产负债表", "单位:人民币元",
            "资产总计  200,000  180,000",
            "负债合计  150,000  140,000",
            "合并利润表", "2026 年 1—9 月",
            "编制单位:"+issuer,
            "单位:"+unit+" 币种:人民币 审计类型:未经审计",
            "2026 年前三季度  2025 年前三季度",
            "项目", "(1-9 月)  (1-9 月)",
            "其中:营业收入  103,100  100,668",
            *rows,
            "六、其他综合收益的税后净额  -78  -2",
            "合并现金流量表", "单位:人民币元",
            "经营活动产生的现金流量净额  5,000  4,000",
        ])

    def csa(self):
        return self.original("sh.600029","中国南方航空股份有限公司","百万元",[
            "四、利润总额(亏损总额以“-”  -1,872  6,093",
            "号填列)",
            "减:所得税费用  1,485  2,097",
            "五、净利润(净亏损以“-”号填  -3,357  3,996",
            "9 / 12", "", "中国南方航空股份有限公司2026 年第三季度报告",
            "", "列)", "(一)按经营持续性分类",
            "1.持续经营净利润(净亏  -3,357  3,996",
            "损以“-”号填列)", "2.终止经营净利润(净亏",
            "损以“-”号填列)", "(二)按所有权归属分类",
            "1.归属于母公司股东的净  -4,305  2,307",
            "利润(净亏损以“-”号填列)",
            "2.少数股东损益(净亏损  948  1,689",
            "以“-”号填列)",
        ])

    def split(self, code):
        # Observed page layouts, with figures deliberately changed to
        # exercise structural extraction rather than memorized constants.
        issuer=("中再资源环境股份有限公司" if code=="sh.600217"
                else "甘肃蓝科石化高新装备股份有限公司")
        total=("四、利润总额(亏损总额以“-”号\n  -1,100.00  2,200.00"
               if code=="sh.600217" else
               "四、利润总额(亏损总额以“-”号  2,200.00\n  -1,100.00")
        return self.original(code,issuer,"元",[
            total, "填列)", "减:所得税费用  -100.00  200.00",
            "五、净利润(净亏损以“-”号填  2,000.00", "  -1,000.00", "列)",
            "(一)按经营持续性分类", "1.持续经营净利润(净亏损",
            "  -1,000.00  2,000.00", "以“-”号填列)",
            "2.终止经营净利润(净亏损", "以“-”号填列)",
            "(二)按所有权归属分类", "1.归属于母公司股东的净利",
            "  -1,200.00  1,500.00", "润(净亏损以“-”号填列)",
            "2.少数股东损益(净亏损以", "  200.00  500.00", "“-”号填列)",
        ])

    def test_csa_page_break_and_unit(self):
        v=extract(self.csa(),"sh.600029")
        self.assertEqual((v["net_profit"],v["prior_net_profit"]),
                         ("-3357000000.00","3996000000.00"))

    def test_split_columns_new_signed_amounts(self):
        for code in ("sh.600217","sh.601798"):
            with self.subTest(code=code):
                v=extract(self.split(code),code)
                self.assertEqual((v["net_profit"],v["prior_net_profit"]),
                                 ("-1000.00","2000.00"))

    def test_reject_conflicting_rows_and_column_order(self):
        for code in ("sh.600217","sh.601798"):
            doc=self.split(code)
            for old,new in (
                ("2026 年前三季度  2025 年前三季度","2025 年前三季度  2026 年前三季度"),
                ("2,000.00\n  -1,000.00","-1,000.00\n  2,000.00"),
                ("-1,200.00  1,500.00","1,500.00  -1,200.00"),
                ("-100.00  200.00","-101.00  200.00"),
                ("  -1,000.00  2,000.00","  1,000.00  2,000.00"),
                ("200.00  500.00","201.00  500.00"),
                ("润(净亏损以“-”号填列)","其他利润"),
                ("(二)按所有权归属分类","(二)按所有权归属分类\n(二)按所有权归属分类"),
                ("2.终止经营净利润(净亏损","2.终止经营净利润(净亏损  10.00  20.00"),
                ("五、净利润(净亏损以“-”号填  2,000.00","五、净利润(净亏损以“-”号填  2,000.00  3,000.00"),
            ):
                with self.subTest(code=code,old=old):
                    self.assertNotEqual(doc,doc.replace(old,new))
                    with self.assertRaisesRegex(ValueError,"row net_profit"):
                        extract(doc.replace(old,new),code)

    def test_reject_csa_unexpected_page_content(self):
        doc=self.csa()
        for old,new in (
            ("9 / 12","9 / 12\n额外金额  100  200"),
            ("中国南方航空股份有限公司2026 年第三季度报告","其他公司2026 年第三季度报告"),
            ("948  1,689","949  1,689"),
            ("-4,305  2,307","2,307  -4,305"),
        ):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(doc.replace(old,new),"sh.600029")


class AdditionalWrappedProfitTest(unittest.TestCase):
    ISSUERS={
        "sh.603055":("浙江台华新材料集团股份有限公司","9 / 18"),
        "sh.603062":("麦加芯彩新材料科技(上海)股份有限公司",None),
        "sh.603879":("永悦科技股份有限公司","10 / 13"),
        "sz.000757":("四川浩物机电股份有限公司","9"),
        "sz.002176":("江西特种电机股份有限公司","8"),
    }

    def doc(self,code):
        issuer,page=self.ISSUERS[code]
        page_lines=[page,issuer+" 2026 年第三季度报告"]
        sh=code.startswith("sh.")
        total_prefix="四、利润总额(亏损总额以“-”"
        net_prefix="五、净利润(净亏损以“-”号"
        rows=[]
        if code=="sh.603062":
            rows+= [total_prefix+"号  2,200.00","  -1,100.00","填列)"]
        else:
            extra,suffix={"sz.000757":("号填","列)"),"sz.002176":("号","填列)")}.get(code,("","号填列)"))
            rows+=[total_prefix+extra,"  -1,100.00  2,200.00",suffix]
        rows+=["减:所得税费用  -100.00  200.00"]
        if code=="sh.603062":
            rows+=[net_prefix+"填  2,000.00","  -1,000.00","列)"]
        elif sh:
            rows+=[net_prefix,"  -1,000.00  2,000.00","填列)"]
        else:
            rows+=[net_prefix+"填  -1,000.00  2,000.00",*page_lines,"列)"]
        loss,suffix={"sh.603062":("净亏损","以“-”号填列)"),
                     "sh.603055":("净亏","损以“-”号填列)"),
                     "sh.603879":("净亏","损以“-”号填列)")}.get(code,("净亏损以","“-”号填列)"))
        rows+=["(一)按经营持续性分类","1.持续经营净利润("+loss,
               "  -1,000.00  2,000.00",suffix,"2.终止经营净利润("+loss,suffix]
        if code=="sh.603879":
            rows+=page_lines
        rows+=["(二)按所有权归属分类"]
        if code in ("sh.603055","sh.603879"):
            rows+=["1.归属于母公司股东的","  -1,200.00  1,500.00","净利润(净亏损以“-”号填列)"]
            if code=="sh.603055":
                rows+=page_lines
            rows+=["2.少数股东损益(净亏损","  200.00  500.00","以“-”号填列)"]
        elif code=="sh.603062":
            rows+=["1.归属于母公司股东的净利","  -1,000.00  2,000.00","润(净亏损以“-”号填列)",
                   "2.少数股东损益(净亏损以","“-”号填列)"]
        else:
            blank=code=="sz.000757"
            rows+=["1.归属于母公司股东的净利润",
                   "  -1,000.00  2,000.00" if blank else "  -1,200.00  1,500.00",
                   "(净亏损以“-”号填列)"]
            if blank:
                rows+=["2.少数股东损益(净亏损以","“-”号填列)"]
            else:
                rows+=["2.少数股东损益(净亏损以“-”","  200.00  500.00","号填列)"]
        if sh:
            return SplitProfitEvidenceTest().original(code,issuer,"元",rows)
        header=["单位:元","项目  本期发生额  上期发生额"]
        if code=="sz.002176":
            header.insert(1,"7")
            header.insert(2,issuer+" 2026 年第三季度报告")
        return "\n".join([code[-6:]+" 2026年第三季度报告",
            "合并资产负债表","单位:人民币元","资产总计  200,000  180,000","负债合计  150,000  140,000",
            "2、合并年初到报告期末利润表",*header,
            "其中:营业收入  103,100  100,668",*rows,"六、其他综合收益的税后净额",
            "合并现金流量表","单位:人民币元","经营活动产生的现金流量净额  5,000  4,000"])

    def test_all_five_wrapped_layouts(self):
        for code in self.ISSUERS:
            with self.subTest(code=code):
                v=extract(self.doc(code),code)
                self.assertEqual((v["net_profit"],v["prior_net_profit"]),("-1000.00","2000.00"))

    def test_reject_changed_tax_and_duplicate_ownership(self):
        for code in self.ISSUERS:
            doc=self.doc(code)
            for old,new in (("-100.00  200.00","-101.00  200.00"),
                            ("(二)按所有权归属分类","(二)按所有权归属分类\n(二)按所有权归属分类"),
                            ("1.持续经营净利润(","1.其他净利润("),
                            ("2.终止经营净利润(","2.其他经营净利润("),
                            ("-1,000.00  2,000.00","2,000.00  -1,000.00")):
                with self.subTest(code=code,old=old),self.assertRaises(ValueError):
                    extract(doc.replace(old,new,1),code)

    def test_reject_page_or_issuer_mismatch(self):
        for code,(issuer,page) in self.ISSUERS.items():
            doc=self.doc(code)
            if page:
                with self.subTest(code=code),self.assertRaises(ValueError):
                    extract(doc.replace(page+"\n"+issuer,page+"\n"+"其他公司",1),code)

    def test_blank_minority_cannot_hide_disagreement(self):
        for code in ("sh.603062","sz.000757"):
            doc=self.doc(code)
            # Mutate only the last occurrence (ownership amount).
            idx=doc.rindex("-1,000.00  2,000.00")
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(doc[:idx]+doc[idx:].replace("-1,000.00  2,000.00","-999.00  2,000.00",1),code)

    def test_explicit_minority_must_reconcile(self):
        for code in ("sh.603055","sh.603879","sz.002176"):
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(self.doc(code).replace("200.00  500.00","200.01  500.00"),code)


class BankProfitContinuationTest(unittest.TestCase):
    def shanghai(self):
        h=["2026 年 1-9 月","编制单位:上海农村商业银行股份有限公司",
           "单位:人民币千元","2026 年 1 月 1 日至 2025 年 1 月 1 日至",
           "项目  9 月 30 日止期间  9 月 30 日止期间","(未经审计)  (未经审计)"]
        return "\n".join(["601825 2026年第三季度报告",
            "合并资产负债表","单位:人民币千元","资产总计  200,000  180,000","负债合计  150,000  140,000",
            "合并利润表",*h,"一、营业收入  103,100  100,668",
            "四、利润总额  13,267,973  12,999,372","减:所得税费用  (2,334,611)  (2,185,624)",
            "五、净利润  10,933,362  10,813,748","(续)","17",*h,
            "五、净利润  10,933,362  10,813,748",
            "(一)按经营持续性分类:","1.持续经营净利润  10,933,362  10,813,748",
            "2.终止经营净利润  -  -","(二)按所有权归属分类:",
            "1.归属于母公司股东的净利润  10,679,269  10,567,377","2.少数股东损益  254,093  246,371",
            "六、其他综合收益的税后净额  (706,181)  (4,290,782)",
            "合并现金流量表","单位:人民币千元","经营活动产生的现金流量净额  5,000  4,000"])

    def citic(self, quarter=True):
        unit="(金额单位为人民币百万元)"
        owners="本集团 本行"
        years="2026 年 2025 年 2026 年 2025 年"
        h=["截至2026年9月30日止9个月期间",unit,owners,years,"1-9 月 "*4,"(未经审计) "*4]
        body=["四、利润总额  66,694  65,471  58,569  57,648",
              "减:所得税费用  (10,537)  (11,204)  (8,954)  (9,807)",
              "五、净利润  56,157  54,267  49,615  47,841"]
        end=["五、净利润  56,157  54,267  49,615  47,841",
             "持续经营净利润  56,157  54,267  49,615  47,841","归属于:",
             "本行股东的净利润  55,293  53,391  49,615  47,841",
             "少数股东损益  864  876  -  -",
             "六、其他综合收益税后净额  (6,457)  (12,756)  (792)  (11,944)"]
        q=["合并利润表及利润表","截至2026年9月30日止3个月期间",unit,owners,years,"7-9 月 "*4,
           "一、营业收入  40,000  30,000  20,000  10,000","五、净利润  17,978  17,193  15,920  14,741"] if quarter else []
        return "\n".join(["601998 2026年第三季度报告",
            "合并资产负债表及资产负债表","2026年9月30日",unit,owners,years,"9月30日 12月31日 9月30日 12月31日",
            "资产总计  200,000  180,000  160,000  150,000","负债合计  150,000  140,000  130,000  120,000",
            "合并利润表及利润表",*h,"一、营业收入  103,100  100,668  90,000  80,000",*body,
            "此财务报表已于 2026 年 10 月 29 日获本行董事会批准。",
            "合并利润表及利润表(续)",*h,*end,*q,
            "合并现金流量表及现金流量表",*h,"经营活动产生的现金流量净额  5,000  4,000  3,000  2,000"])

    def test_two_bank_repeated_profit_and_scales(self):
        for code,doc,want in (("sh.601825",self.shanghai(),("10933362000.00","10813748000.00")),
                              ("sh.601998",self.citic(),("56157000000.00","54267000000.00"))):
            with self.subTest(code=code):
                v=extract(doc,code)
                self.assertEqual((v["net_profit"],v["prior_net_profit"]),want)

    def test_shanghai_reject_duplicate_and_tamper(self):
        for old,new in (("(续)","其他说明"),
                        ("254,093  246,371","254,094  246,371"),
                        ("(2,334,611)","2,334,611"),
                        ("2.终止经营净利润  -  -","2.终止经营净利润  1  -"),
                        ("五、净利润  10,933,362  10,813,748","五、净利润  10,933,362  10,813,748\n五、净利润  10,933,362  10,813,748")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(self.shanghai().replace(old,new,1),"sh.601825")
        doc=self.shanghai()
        n=doc.rindex("2026 年 1 月 1 日至 2025 年 1 月 1 日至")
        with self.assertRaisesRegex(ValueError,"row net_profit"):
            extract(doc[:n]+doc[n:].replace("2026 年 1 月 1 日至 2025 年 1 月 1 日至","2025 年 1 月 1 日至 2026 年 1 月 1 日至",1),"sh.601825")

    def test_citic_reject_four_column_and_minority_tampering(self):
        doc=self.citic()
        for old,new in (("49,615  47,841","49,616  47,841"),
                        ("864  876  -  -","864  876  1  -"),
                        ("55,293  53,391","55,294  53,391"),
                        ("(8,954)","8,954"),
                        ("持续经营净利润  56,157","持续经营净利润  56,158"),
                        ("归属于:","其他:")):
            with self.subTest(old=old),self.assertRaisesRegex(ValueError,"row net_profit"):
                extract(doc.replace(old,new,1),"sh.601998")

    def test_citic_reject_swapped_continuation_owner_and_period(self):
        doc=self.citic()
        n=doc.index("合并利润表及利润表(续)")
        for old,new in (("本集团 本行","本行 本集团"),
                        ("1-9 月 1-9 月 1-9 月 1-9 月","7-9 月 7-9 月 7-9 月 7-9 月"),
                        ("2026 年 2025 年 2026 年 2025 年","2025 年 2026 年 2025 年 2026 年")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                extract(doc[:n]+doc[n:].replace(old,new,1),"sh.601998")


class CashFlowReconciliationTest(unittest.TestCase):
    # Bounded rows of the hash-verified Q3 originals; these are regression
    # fixtures, not production values inferred from an issuer table.
    CASH_ROWS={
        'sh.601618': [
            '合并现金流量表',
            '2026 年 1—9 月',
            '编制单位:中国冶金科工股份有限公司',
            '单位:千元 币种:人民币 审计类型:未经审计',
            '2026 年前三季度  2025 年前三季度',
            '项目',
            '(1-9 月)  (1-9 月)',
            '一、经营活动产生的现金流量:',
            '销售商品、提供劳务收到的现金  266,165,788  306,248,732',
            '收到的税费返还  365,407  793,875',
            '收到其他与经营活动有关的现金  16,012,031  8,171,880',
            '经营活动现金流入小计  282,543,226  315,214,487',
            '购买商品、接受劳务支付的现金  260,483,929  286,964,633',
            '支付给职工及为职工支付的现金  18,728,678  19,875,280',
            '支付的各项税费  7,036,909  8,659,419',
            '支付其他与经营活动有关的现金  16,160,109  19,106,251',
            '经营活动现金流出小计  302,409,625  334,605,583',
            '经营活动产生的现金流量净额  (19,866,399)  (19,391,096)',
            '二、投资活动产生的现金流量:',
        ],
        'sh.601668': [
            '合并现金流量表',
            '2026 年 1—9 月',
            '编制单位:中国建筑股份有限公司',
            '单位:千元  币种:人民币  审计类型:未经审计',
            '2026 年前三季度  2025 年前三季度',
            '项目',
            '(1-9 月)  (1-9 月)(经重述)',
            '一、经营活动产生的现金流量:',
            '销售商品、提供劳务收到的现金  1,341,862,560  1,542,009,640',
            '收到的税费返还  1,146,278  1,060,866',
            '收到其他与经营活动有关的现金  32,709,790  34,832,386',
            '经营活动现金流入小计  1,375,718,628  1,577,902,892',
            '购买商品、接受劳务支付的现金  1,246,251,881  1,488,507,693',
            '支付给职工及为职工支付的现金  78,768,465  71,046,136',
            '支付的各项税费  47,185,128  48,462,355',
            '支付其他与经营活动有关的现金  48,906,306  39,478,195',
            '经营活动现金流出小计  1,421,111,780  1,647,494,379',
            '经营活动产生的现金流量净',
            '-45,393,152  -69,591,487',
            '额',
            '二、投资活动产生的现金流量:',
        ],
        'sz.000002': [
            '3、合并年初到报告期末现金流量表',
            '单位:元',
            '项目  本期发生额  上期发生额',
            '一、经营活动产生的现金流量:',
            '销售商品、提供劳务收到的现金  69,312,839,667.22  90,445,466,278.83',
            '收到其他与经营活动有关的现金  8,652,038,724.83  16,459,518,759.49',
            '经营活动现金流入小计  77,964,878,392.05  106,904,985,038.32',
            '购买商品、接受劳务支付的现金  50,579,449,557.01  71,942,906,627.19',
            '支付给职工以及为职工支付的现金  14,606,856,041.59  15,058,771,935.99',
            '支付的各项税费  10,038,384,731.05  15,587,673,015.03',
            '支付其他与经营活动有关的现金  4,962,539,034.24  10,204,981,289.77',
            '经营活动现金流出小计  80,187,229,363.89  112,794,332,867.98',
            '经营活动产生的现金流量净额  (2,222,350,971.84)  (5,889,347,829.66)',
            '二、投资活动产生的现金流量:',
        ],
        'sz.000750': [
            '合并现金流量表(未经审计)',
            '编制单位:国海证券股份有限公司  单位:人民币元',
            '项目  2026 年 1-9 月  2025 年 1-9 月',
            '一、经营活动产生的现金流量:',
            '收取利息、手续费及佣金的现金  3,192,195,458.56  2,842,586,449.20',
            '回购业务资金净增加额  7,947,296,519.09  13,193,556,086.73',
            '融出资金净减少额  585,490,048.41  -',
            '代理买卖证券收到的现金净额  2,098,937,325.61  3,721,164,297.48',
            '收到其他与经营活动有关的现金  1,838,863,995.91  1,439,819,120.42',
            '经营活动现金流入小计  15,662,783,347.58  21,197,125,953.83',
            '为交易目的而持有的金融工具净增加额  568,399,126.28  2,087,293,546.17',
            '支付利息、手续费及佣金的现金  636,621,446.01  564,517,275.80',
            '拆入资金净减少额  350,000,000.00  1,800,000,000.00',
            '融出资金净增加额  -  1,774,142,008.31',
            '支付给职工以及为职工支付的现金  1,265,657,019.65  1,128,680,710.01',
            '支付的各项税费  401,483,345.06  401,165,567.42',
            '支付其他与经营活动有关的现金  2,308,462,028.40  2,681,115,921.40',
            '经营活动现金流出小计  5,530,622,965.40  10,436,915,029.11',
            '经营活动产生/使用的现金流量净额  10,132,160,382.18  10,760,210,924.72',
            '二、投资活动产生的现金流量:',
        ],
    }

    def doc(self,code):
        return "\n".join([code[-6:]+" 2026年第三季度报告",
            "合并资产负债表","单位:人民币元","资产总计  200,000  180,000","负债合计  150,000  140,000",
            "合并利润表","单位:人民币元","项目 2026年1-9月 2025年1-9月",
            "其中:营业收入  103,100  100,668","五、净利润  3,000  2,700",
            *self.CASH_ROWS[code]])

    def test_exact_original_cash_layouts(self):
        expected={"sh.601618":"-19866399000.00","sh.601668":"-45393152000.00",
                  "sz.000002":"-2222350971.84","sz.000750":"10132160382.18"}
        for code,want in expected.items():
            with self.subTest(code=code):
                self.assertEqual(extract(self.doc(code),code)["operating_cash_flow"],want)

    def test_reject_changed_components_and_subtotals(self):
        for code in self.CASH_ROWS:
            doc=self.doc(code)
            for label in ("经营活动现金流入小计","经营活动现金流出小计"):
                line=next(x for x in self.CASH_ROWS[code] if x.startswith(label))
                with self.subTest(code=code,label=label),self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
                    extract(doc.replace(line,label+"  0  0"),code)
            line=self.CASH_ROWS[code][next(i for i,x in enumerate(self.CASH_ROWS[code]) if x=="一、经营活动产生的现金流量:")+1]
            with self.subTest(code=code,component=line),self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
                extract(doc.replace(line,line.split("  ")[0]+"  0  0"),code)

    def test_reject_missing_split_suffix_and_wrong_restatement(self):
        doc=self.doc("sh.601668")
        for changed in (doc.replace("\n额\n","\n净额\n"),doc.replace("(经重述)",""),
                        doc.replace("-45,393,152","45,393,152"),doc.replace("\n-45,393,152  -69,591,487\n","\n")):
            with self.subTest(changed=changed[-200:]),self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
                extract(changed,"sh.601668")

    def test_reject_misplaced_dashes_and_duplicate_net(self):
        doc=self.doc("sz.000750")
        net=next(x for x in self.CASH_ROWS["sz.000750"] if x.startswith("经营活动产生/使用"))
        for changed in (doc.replace(net,net+"\n"+net),doc.replace(net,"经营活动产生/使用的现金流量净额  -  -"),
                        doc.replace("585,490,048.41  -","585,490,048.41  1")):
            with self.subTest(changed=changed[-150:]),self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
                extract(changed,"sz.000750")

    def test_reject_swapped_current_and_prior_header(self):
        doc=self.doc("sz.000750")
        with self.assertRaisesRegex(ValueError,"row operating_cash_flow"):
            extract(doc.replace("2026 年 1-9 月  2025 年 1-9 月","2025 年 1-9 月  2026 年 1-9 月"),"sz.000750")


if __name__ == "__main__":
    unittest.main()
