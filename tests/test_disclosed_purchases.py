from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from analysis import disclosed_purchases as d

TITLE = "Example (NYSE:ABC) Stock Purchase Disclosed by Rep. Jane Doe - News"


class Disclosed(TestCase):
    def test_separate_from_registered_rule(self):
        self.assertIsNone(d.purchase(TITLE))
        self.assertEqual(d.match(TITLE)["symbol"],"ABC")
        for word in ("Revealed","Denied","Disclosed?"):
            self.assertIsNone(d.match(TITLE.replace("Disclosed",word)))
        for prefix in ("Rumor: ","Options ","Other (NYSE:XYZ) "):
            self.assertIsNone(d.match(prefix+TITLE))

    def test_first_receipt_and_no_backdating(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            pub = d.END-d.timedelta(days=2)
            for hours in (7,8):
                t = pub+d.timedelta(hours=hours)
                row = dict(title=TITLE,url="https://example.org/news",published=pub.isoformat(),seen=t.isoformat())
                d.publish(root/d.BASE/t.strftime("%Y%m%dT%HZ.json"),dict(query=d.QUERY,anchor=t.isoformat(),hits=[row]))
            first, = d.review(root,d.END)
            self.assertFalse(first["within_6h"])
            self.assertEqual(first["received"],pub+d.timedelta(hours=7))
            with self.assertRaises(ValueError):
                d.review(root,pub)
