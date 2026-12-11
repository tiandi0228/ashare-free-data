"""Replay the issuer PDF and make table-scope errors fail closed."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unittest

from collector.p2_financial_statement_extract import extract


CODE = "sz.002142"
SHA256 = "701d03eb0d6697df8534f5fcf39ccfbeddb2e9e378cd805548bdbee5f0511bce"
# Consolidated figures in RMB yuan, not bank-only, Q3-only, or attributable profit.
EXPECTED = {
    "revenue": "61212000000.00",
    "prior_revenue": "54976000000.00",
    "net_profit": "25393000000.00",
    "prior_net_profit": "22578000000.00",
    "operating_cash_flow": "144515000000.00",
    "assets": "4097354000000.00",
    "liabilities": "3809931000000.00",
}


@unittest.skipUnless(os.environ.get("NBCB_ORIGINAL_PDF"), "requires the pinned issuer PDF")
class NingboOriginalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pdf = Path(os.environ["NBCB_ORIGINAL_PDF"])
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA256:
            raise ValueError("Ningbo original PDF SHA-256 does not match")
        cls.text = subprocess.run(
            ["pdftotext", "-layout", str(pdf), "-"],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=30,
        ).stdout

    def test_all_seven_match_original(self):
        actual = extract(self.text, CODE)
        self.assertEqual(actual, EXPECTED)
        print("P2_NINGBO_ORIGINAL_REPLAY " + json.dumps({
            "code": CODE, "pdf_sha256": SHA256, "values": actual,
            "trade_gate": "BLOCKED", "eligible_for_trading": False, "orders": [],
        }, sort_keys=True))

    def assert_rejected(self, text, error):
        self.assertNotEqual(text, self.text, "test mutation had no effect")
        with self.assertRaisesRegex(ValueError, error):
            extract(text, CODE)

    def test_scope_columns_must_be_in_verified_order(self):
        for heading in ("合并及银行资产负债表", "合并及银行现金流量表"):
            with self.subTest(heading=heading):
                i = self.text.index(heading)
                modified, count = re.subn(r"(?m)^([ \t]*)合并([ \t]+)银行[ \t]*$",
                                          r"\1银行\2合并", self.text[i:], count=1)
                self.assertEqual(count, 1)
                self.assert_rejected(self.text[:i] + modified, "unverified header " + heading)

    def test_reject_income_in_wrong_period_order(self):
        i = self.text.index("合并利润表")
        changed = self.text[i:].replace("2026 年 7-9 月", "2026 年 1-9 月", 1)
        self.assert_rejected(self.text[:i] + changed, "unverified header 合并利润表")

    def test_reject_duplicate_consolidated_income_heading(self):
        self.assert_rejected(self.text.replace("合并利润表", "合并利润表\n合并利润表", 1),
                             "duplicate section")

    def test_reject_missing_bank_income_boundary(self):
        changed, count = re.subn(r"(?m)^[ \t]*利润表[ \t]*$", "未验证利润表", self.text, count=1)
        self.assertEqual(count, 1)
        self.assert_rejected(changed, "missing or duplicate section 利润表")

    def test_reject_wrong_units(self):
        i = self.text.index("合并利润表")
        changed = self.text[i:].replace("人民币百万元", "人民币千元", 1)
        self.assert_rejected(self.text[:i] + changed, "unverified header 合并利润表")

    def test_reject_wrong_announcement(self):
        self.assert_rejected(self.text.replace("2026-040", "2026-041", 1), "wrong report identity")

    def test_reject_missing_consolidated_asset_column(self):
        i = self.text.index("合并及银行资产负债表")
        changed = self.text[i:].replace("4,097,354", "", 1)
        self.assert_rejected(self.text[:i] + changed, "malformed row 资产总计")
