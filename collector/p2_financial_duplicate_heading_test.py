import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement

class DuplicateHeading(unittest.TestCase):
    def setUp(self):
        self.text=statement("五、净利润    12.00    10.00")
    def test_empty_repeat(self):
        expected=extract(self.text,"sh.603108")
        for heading in ("合并资产负债表","合并利润表","合并现金流量表"):
            with self.subTest(heading=heading):
                self.assertEqual(extract(self.text.replace(heading,heading+"\n  \n"+heading),"sh.603108"),expected)
    def test_populated_repeat_rejected(self):
        for insertion in ("合并利润表\n单位:元\n合并利润表","合并利润表\n营业收入 12.00 11.00\n合并利润表"):
            with self.subTest(insertion=insertion),self.assertRaisesRegex(ValueError,"duplicate consolidated section"):
                extract(self.text.replace("合并利润表",insertion),"sh.603108")
    def test_nonconsecutive_repeat_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicate consolidated section"):
            extract(self.text+"\n合并利润表\n","sh.603108")

if __name__=="__main__":unittest.main()
