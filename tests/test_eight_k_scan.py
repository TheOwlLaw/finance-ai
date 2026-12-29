from unittest import TestCase
from unittest.mock import patch
from analysis import eight_k_scan as scan
from analysis.eight_k_results import exhibits
from analysis.wgo_revision import changes, ranges


class EarningsScanTests(TestCase):
    def test_joint_filing_and_missing_index_row(self):
        raw = b"1|A|8-K|20261218|edgar/data/1/k.txt\n2|B|8-K|20261218|edgar/data/2/k.txt"
        hit = dict(_id="k:file",_source=dict(form="8-K",adsh="k",file_date=scan.DAY,ciks=["1","2"]))
        with patch.object(scan,"PIN",scan.sha256(raw).hexdigest()):
            self.assertEqual(list(scan.reconcile(raw,[hit])),["k"])
            for rows in ([],[hit,hit]):
                with self.assertRaises(ValueError):
                    scan.reconcile(raw,rows)

    def test_exhibit_only(self):
        doc = b"<SEC-DOCUMENT>k.txt\n<DOCUMENT><TYPE>8-K\n<TEXT>omit</TEXT></DOCUMENT><DOCUMENT><TYPE>EX-99.1\n<TEXT>keep</TEXT></DOCUMENT></SEC-DOCUMENT>"
        self.assertEqual(exhibits(doc,"k")[0]["text"],"keep")
        with self.assertRaises(ValueError):
            exhibits(doc,"other")

    def test_ranges(self):
        text = """in Fiscal 2027 the Company expects:
        Consolidated net revenues in the range of $1.00 to $3.00 billion;
        Reported earnings per diluted share in the range of $0.10 to $0.20;
        Adjusted earnings per diluted share in the range of $1.00 to $3.00(2)"""
        self.assertEqual(changes(text,text.replace("$3.00","$2.00"))["adjusted_eps"][2],-25)
        for bad in ("million",""):
            with self.assertRaises(ValueError):
                ranges(text.replace("billion",bad))
        with self.assertRaises(ValueError):
            changes(text,text.replace("2027","2028"))

    def test_date_specific_reconciliation(self):
        raw = b"1|A|8-K|20261223|edgar/data/1/k.txt"
        digest = scan.sha256(raw).hexdigest()
        hit = dict(_id="k:file", _source=dict(form="8-K", adsh="k",
                                             file_date="2026-12-23", ciks=["1"]))
        self.assertIn("k", scan.reconcile(raw, [hit], "2026-12-23", digest))
        with self.assertRaisesRegex(ValueError, "Wrong index date"):
            scan.reconcile(raw, [hit], "2026-12-22", digest)
        with self.assertRaisesRegex(ValueError, "Daily index changed"):
            scan.reconcile(raw + b" ", [hit], "2026-12-23", digest)
