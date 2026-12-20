from unittest import TestCase

from analysis.form4_index import entries, review
from test_form4_intake import DOC

KEY = "000123456726123456"
HEADER = (b"ACCESSION NUMBER: 0001234567-26-123456\n"
          b"<ACCEPTANCE-DATETIME>20261217183000\n<DOCUMENT>")
LINE = b"123|EXAMPLE|4|20261218|edgar/data/123/0001234567-26-123456.txt"


class IndexTests(TestCase):
    def test_group_by_accession(self):
        owner = LINE.replace(b"123|", b"456|").replace(b"/123/", b"/456/")
        grouped = entries(b"\n".join([LINE, owner, LINE, LINE.replace(b"|4|", b"|4/A|")]), "20261218")
        self.assertEqual(list(grouped), [KEY])
        self.assertEqual(set(grouped[KEY]), {123, 456})

    def test_reject_bad_index(self):
        for bad in [LINE.replace(b"/123/", b"/999/"), LINE.replace(b"/123/", b"/../"),
                    LINE.replace(b"1218", b"1217")]:
            with self.assertRaises(ValueError):
                entries(bad, "20261218")

    def test_accepted_is_not_observed(self):
        item = review(HEADER + DOC, KEY, 123, "ABC")
        self.assertEqual(float(item["value"]), 12300)
        self.assertNotEqual(item["checked"], item["accepted"])

    def test_identity(self):
        for k, c, s in [(KEY, 321, "ABC"), (KEY, 123, "DEF"), ("0"*18, 123, "ABC")]:
            with self.assertRaises(ValueError):
                review(HEADER + DOC, k, c, s)
