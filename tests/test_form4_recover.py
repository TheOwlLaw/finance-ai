from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis import form4_recover as recovery
from test_form4_index import HEADER, KEY, DOC


class RecoveryTests(TestCase):
    def test_resolve_owner_first(self):
        item = recovery.recover(HEADER + DOC, KEY, {456: "owner", 123: "issuer"})
        self.assertEqual(item["cik"], 123)
        with self.assertRaises(ValueError):
            recovery.recover(HEADER + DOC, KEY, {456: "owner"})
        with self.assertRaises(ValueError):
            recovery.recover(HEADER + DOC + DOC, KEY, {123: "issuer"})

    def test_date_gate(self):
        with self.assertRaises(ValueError):
            recovery.daily_index(date.max, "test")

    def test_distinct_and_invalid_archives(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(recovery, "ROOT", root / "intake"), patch.object(recovery, "ARCHIVE", root):
                recovery.ROOT.mkdir()
                groups = {KEY: {123: "issuer"}}
                url = f"https://www.sec.gov/Archives/edgar/data/123/{KEY}/0001234567-26-123456-index.htm"
                recovery.store(recovery.ROOT / f"{KEY}.json", dict(url=url))
                self.assertEqual(recovery.verified(groups), {KEY})
                recovery.store(root / f"{KEY}-123.json", dict(key=KEY, cik=123))
                self.assertEqual(recovery.verified(groups), {KEY})
                recovery.store(root / f"{KEY}-456.json", dict(key=KEY, cik=456))
                with self.assertRaises(ValueError):
                    recovery.verified(groups)

class RecoveryReportTests(TestCase):
    def test_identity_and_time(self):
        from analysis.form4_recovery_report import classify
        item = recovery.recover(HEADER + DOC, KEY, {123: "issuer"})
        mapping = {"ABC": {123}}
        self.assertEqual(classify(item, mapping), ("Direct screen", 12300))
        self.assertEqual(classify(item, {"ABC": {123, 321}})[0], "Unconfirmed ticker")
        self.assertEqual(classify(dict(item, mapped=False), mapping)[0], "Unconfirmed ticker")
        with self.assertRaises(ValueError):
            classify(dict(item, value="0"), mapping)
        with self.assertRaises(ValueError):
            classify(dict(item, checked="2020-01-01T00:00:00Z"), mapping)

    def test_indirect(self):
        from analysis.form4_recovery_report import classify
        raw = HEADER + DOC.replace(b">D<", b">I<")
        item = recovery.recover(raw, KEY, {123: "issuer"})
        self.assertEqual(classify(item, {"ABC": {123}}), ("No direct purchases", 12300))
