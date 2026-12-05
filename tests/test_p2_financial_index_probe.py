import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from collector.p2_financial_index_probe import match
from collector.p2_financial_pdf_pilot import SOURCES
class IndexTests(unittest.TestCase):
    def setUp(self):
        self.s=SOURCES[0];code,day,ident,*_=self.s
        self.r=dict(announcement_id=ident,official_pdf_url=f"https://static.cninfo.com.cn/finalpage/{day}/{ident}.PDF",index_published_milliseconds_unverified=int(datetime.fromisoformat(day).replace(tzinfo=ZoneInfo("Asia/Shanghai")).timestamp()*1000),announcement_title_unverified="2026年第三季度报告")
    def test_match(self):
        self.assertEqual(match([self.r],self.s)["status"],"INDEX_ID_DATE_TITLE_MATCHED")
    def test_missing(self):
        self.assertEqual(match([],self.s)["status"],"INDEX_ID_NOT_MATCHED")
    def test_wrong_date(self):
        self.r["index_published_milliseconds_unverified"]+=86400000
        self.assertEqual(match([self.r],self.s)["status"],"INDEX_METADATA_MISMATCH")
    def test_wrong_title(self):
        self.r["announcement_title_unverified"]="2026年第三季度报告更正公告"
        self.r["announcement_id"]="other"
        self.assertEqual(match([self.r],self.s)["status"],"INDEX_ID_NOT_MATCHED")
    def test_bad_timestamp(self):
        self.r["index_published_milliseconds_unverified"]=None
        self.assertEqual(match([self.r],self.s)["status"],"INDEX_DATE_INVALID")
