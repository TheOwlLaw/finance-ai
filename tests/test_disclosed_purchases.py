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

    def test_baseline_new_reports_and_missing_closed_hours(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            start = d.END-d.timedelta(hours=10)
            self.assertEqual(d.coverage(root,start),([],None))
            for offset in (0,2):
                t = start+d.timedelta(hours=offset)
                pub = start+d.timedelta(minutes=1 if offset else -1)
                row = dict(title=TITLE,url="https://example.org/news",published=pub.isoformat(),seen=t.isoformat())
                d.publish(root/d.BASE/t.strftime("%Y%m%dT%HZ.json"),dict(query=d.QUERY,anchor=t.isoformat(),hits=[row]))
            rows, stats = d.coverage(root,start+d.timedelta(hours=3,minutes=50))
            self.assertEqual(len(rows),2)
            self.assertEqual(stats["historical"],1)
            self.assertEqual(stats["new"],1)
            self.assertEqual(stats["timely"],1)
            self.assertEqual(stats["missing"],1)
            self.assertEqual(d.coverage(root,d.END+d.timedelta(days=1))[1]["missing"],8)

    def test_prior_coverage_requires_earlier_receipt_and_exact_timestamp(self):
        seen = d.END-d.timedelta(days=1)
        pub = seen-d.timedelta(days=2)
        row = dict(symbol="ABC",reported_name="Rep. Jane Doe",published=pub,received=seen)
        def prior(age,name="Rep. Jane Doe",seconds=0):
            return dict(symbol="ABC",speaker=name,observed=(seen-d.timedelta(days=age)).isoformat(),
                        published=(pub+d.timedelta(seconds=seconds)).isoformat())
        archive = [prior(0),prior(-1),prior(8)]
        def label():
            return d.overlaps([row],archive)[0]["prior_coverage"]
        self.assertEqual(label(),"No earlier ticker match")
        archive.append(prior(1,"Rep. John Doe"))
        self.assertEqual(label(),"Different name")
        archive.append(prior(1,seconds=1))
        self.assertEqual(label(),"Same name only")
        archive.append(prior(1))
        self.assertEqual(label(),"Same name and publication time")
        self.assertNotIn("prior_coverage",row)
