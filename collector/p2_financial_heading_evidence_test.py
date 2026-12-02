import unittest
from collector.p2_financial_heading_evidence import classify
class HeadingEvidence(unittest.TestCase):
    def test_layouts(self):
        for headings,expected in (
            ([[1,"合并及银行资产负债表"],[2,"合并及银行资产负债表（续）"]],"COMBINED_COLUMNS_REQUIRE_MAPPING"),
            ([[1,"合并资产负债表及资产负债表"]],"COMBINED_COLUMNS_REQUIRE_MAPPING"),
            ([[1,"合并资产负债表"],[2,"合并资产负债表"]],"REPEATED_STATEMENTS_REQUIRE_PERIOD_PROOF"),
            ([[1,"（一）截至 2026 年 9 月 30 日和 2025 年 12 月 31 日的合并资产负债表"]],"DATED_CONSOLIDATED_HEADINGS"),
            ([[1,"资产负债表"]],"UNQUALIFIED_SCOPE_REQUIRE_PROOF"),
            ([[1,"合并资产负债表"],[2,"合并资产负债表（续）"]],"OTHER_LAYOUT")):
            with self.subTest(headings=headings):
                r=classify(dict(headings=headings))
                self.assertEqual(r["layout"],expected)
                self.assertFalse(r["eligible_for_promotion"])
if __name__=="__main__":unittest.main()
