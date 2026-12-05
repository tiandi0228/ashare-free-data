import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class ChapterHeading(unittest.TestCase):
    def setUp(self):
        self.base=statement("五、净利润    12.00    10.00")
        self.issuer="中国国际海运集装箱(集团)股份有限公司"
        self.prefix=self.issuer+" 2026 年第三季度报告\n"
        self.wrapper="1、合并资产负债表\n\n"+self.issuer+"\n"
    def test_exact_issuer_wrapper(self):
        s=self.prefix+self.base.replace("合并资产负债表",self.wrapper+"合并资产负债表")
        self.assertEqual(extract(s,"sh.603108"),extract(self.base,"sh.603108"))
    def test_other_issuer_or_data_rejected(self):
        for wrapper in (self.wrapper.replace(self.issuer,"其他股份有限公司"),self.wrapper+"资产总计  90.00  80.00\n"):
            with self.subTest(wrapper=wrapper),self.assertRaises(ValueError):
                extract(self.prefix+self.base.replace("合并资产负债表",wrapper+"合并资产负债表"),"sh.603108")
if __name__=="__main__":unittest.main()
