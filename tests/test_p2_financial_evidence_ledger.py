import unittest
from collector.p2_financial_evidence_ledger import merge,FIELDS
class LedgerTests(unittest.TestCase):
    def row(self,source="a",digest="0"*64,vals=None,ident="1"):
        return dict(code="sh.600066",announcement_id=ident,source_sha256=digest,source=source,values=vals)
    def test_keep_values(self):
        v={k:"1" for k in FIELDS}
        r=merge([self.row(vals=v),self.row("b")])
        self.assertEqual(r[0]["status"],"VALUES_RESEARCH_ONLY")
        self.assertEqual(len(r[0]["versions"][0]["sources"]),2)
    def test_conflict(self):
        r=merge([self.row(vals={k:"1" for k in FIELDS}),self.row("b",vals={k:"2" for k in FIELDS})])
        self.assertEqual(r[0]["status"],"VALUE_CONFLICT_REVIEW")
    def test_revision(self):
        r=merge([self.row(),self.row("b",ident="2")])
        self.assertEqual(r[0]["status"],"MULTIPLE_ORIGINALS_REVIEW")
    def test_pdf_only(self):
        self.assertEqual(merge([self.row()])[0]["status"],"PDF_ONLY")
    def test_bad_fields(self):
        with self.assertRaises(ValueError):merge([self.row(vals={"revenue":"1"})])
