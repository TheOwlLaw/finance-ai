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
            self.assertIsNone(rows[1]["first_search_minutes"])
            self.assertEqual(rows[0]["first_search_minutes"],119)
            self.assertEqual(rows[0]["earlier_searches"],0)
            self.assertEqual(rows[0]["receipt_seconds"],0)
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

    def test_blind_time_includes_open_gap_and_stops_at_end(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            start = d.END-d.timedelta(hours=17)
            for t in (start,start+d.timedelta(hours=8)):
                d.publish(root/d.BASE/t.strftime("%Y%m%dT%HZ.json"),
                          dict(query=d.QUERY,anchor=t.isoformat(),hits=[]))
            stats = d.coverage(root,start+d.timedelta(hours=9))[1]
            self.assertFalse(stats["stale"])
            self.assertEqual(stats["blind_seconds"],7200)
            self.assertTrue(d.coverage(root,d.END-d.timedelta(minutes=1))[1]["stale"])
            stats = d.coverage(root,d.END+d.timedelta(days=1))[1]
            self.assertFalse(stats["stale"])
            self.assertEqual(stats["blind_seconds"],5*3600)
            self.assertEqual(stats["mature_seconds"],11*3600)

    def test_throttled_poll_does_not_count_as_coverage(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        with TemporaryDirectory() as folder, patch.object(d.GdeltNewsAdapter,"_fetch_rss_fallback") as fetch:
            root = Path(folder)
            now = d.END-d.timedelta(hours=5)
            fetch.side_effect = HTTPError("https://example.org",429,"slow",{"Retry-After":"3600"},None)
            with patch.object(d,"utc_now",return_value=now), self.assertRaises(HTTPError):
                d.hourly(root,now)
            self.assertEqual(d.paused_until(root,now),now+d.timedelta(hours=1))
            self.assertIsNone(d.paused_until(root,now+d.timedelta(hours=1)))
            d.hourly(root,now+d.timedelta(minutes=45))
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(d.coverage(root,now+d.timedelta(minutes=45)),([],None))
            fetch.side_effect = None
            fetch.return_value = []
            d.hourly(root,now+d.timedelta(hours=1))
            self.assertEqual(fetch.call_count,2)

    def test_other_wording_preserved_outside_trial(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        now = d.END-d.timedelta(days=1)
        def article(title,hours):
            return SimpleNamespace(title=title,published_at=now-d.timedelta(hours=hours),
                                   retrieved_at=now,canonical_url="https://example.org/abc")
        rows = [article(TITLE,8),article("Rep. Lucy McBath Purchases Shares of Seagate Technology Holdings PLC (NASDAQ:STX) - MarketBeat",1),
                article("Unknown wording",2),article(TITLE,-1)]
        with TemporaryDirectory() as tmp, patch.object(d,"fetch_rss",return_value=rows):
            root = Path(tmp)
            d.hourly(root,now)
            info = d.latest_search(root,now)
            self.assertEqual([info[k] for k in ("total","eligible","matched","timely")],[4,3,1,2])
            self.assertEqual(info["other"][0]["symbol"],"STX")
            self.assertEqual([r["symbol"] for r in d.review(root,now)],["ABC"])
            self.assertEqual(d.diagnostics([],now)["newest"],None)
