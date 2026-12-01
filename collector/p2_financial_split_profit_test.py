import unittest
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_profit_layout_test import statement
class SplitProfit(unittest.TestCase):
    def test_observed_three_line(self):
        for a,b in (("512,662,566.72","428,263,855.76"),("437,289,779.16","674,733,851.52"),("-147.00","-126.00")):
            s=statement('五、净利润(净亏损以“-”号\n          '+a+'       '+b+'\n填列)')
            v=extract(s,"sh.603108")
            self.assertEqual((v["net_profit"],v["prior_net_profit"]),(a.replace(",",""),b.replace(",","")))
    def test_reject_ambiguous(self):
        for row in ('五、净利润(净亏损以“-”号填      165,396,797.32\n    73,136,634.05\n列)','五、净利润(净亏损以“-”号\n  12.00  11.00\n错误)','五、净利润(净亏损以“-”号\n  12.00  11.00  10.00\n填列)','五、净利润(净亏损以“-”号\n  12.00  11.00\n填列)\n五、净利润  3.00  2.00'):
            with self.subTest(row=row),self.assertRaises(ValueError):
                extract(statement(row),"sh.603108")
if __name__=="__main__":unittest.main()
