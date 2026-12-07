import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from collector.p2_financial_discovery import classify,select
class DiscoveryTests(unittest.TestCase):
    def row(self,ident="1",title="2026年第三季度报告",day="2026-10-27"):
        return dict(announcement_id=ident,announcement_title_unverified=title,official_pdf_url="https://static.cninfo.com.cn/finalpage/"+day+"/"+ident+".PDF",index_published_milliseconds_unverified=int(datetime.fromisoformat(day).replace(tzinfo=ZoneInfo("Asia/Shanghai")).timestamp()*1000))
    def test_single(self):
        self.assertEqual(classify([self.row()])["status"],"SINGLE_REPORT_DISCOVERED")
    def test_revision(self):
        self.assertEqual(classify([self.row(),self.row("2","2026年第三季度报告更正公告")])["status"],"REVISION_OR_MULTIPLE_REPORTS_REVIEW")
    def test_duplicate(self):
        with self.assertRaises(ValueError):classify([self.row(),self.row()])
    def test_future(self):
        self.assertEqual(classify([self.row(day="2026-11-26")])["reports"],[])
    def test_summary_excluded(self):
        self.assertEqual(classify([self.row(title="2026年第三季度报告摘要")])["reports"],[])
    def test_selection(self):
        codes=["sz.%06d"%i for i in range(3194)]
        a=dict(trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False,target_asof="2026-11-25",accepted_issuers=3194,full_universe_observed=True,results=[dict(code=c) for c in codes])
        r=select(a)
        self.assertEqual(len(set(r)),20)
        self.assertEqual(r[0],"sz.000651")
