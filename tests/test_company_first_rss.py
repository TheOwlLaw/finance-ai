from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from analysis import company_first_rss as rss


class CompanySearchTests(TestCase):
    def test_first_receipt_duplicate_and_future(self):
        now = rss.END-rss.timedelta(hours=5)
        def hit(title):
            return SimpleNamespace(title=title,published_at=now,canonical_url="https://example.org/a",retrieved_at=now)
        with TemporaryDirectory() as folder, patch.object(rss,"fetch_rss") as fetch, patch.object(rss,"utc_now",return_value=now):
            root = Path(folder)
            fetch.return_value = [hit("Nvidia backed by Trump - A"),hit("Nvidia backed by Trump - B"),
                                  hit("Nvidia backs Trump")]
            rss.hourly(root,now)
            rss.hourly(root,now)
            self.assertEqual(fetch.call_count,1)
            last,rows = rss.review(root,now)
            self.assertEqual(last,(now,3))
            self.assertEqual([r["Company"] for r in rows],["NVDA"])
            with self.assertRaises(ValueError):
                rss.review(root,now-rss.timedelta(seconds=1))

    def test_shared_cooldown(self):
        with TemporaryDirectory() as folder, patch.object(rss,"paused_until",return_value=rss.END), patch.object(rss,"fetch_rss") as fetch:
            rss.hourly(Path(folder),rss.END-rss.timedelta(hours=1))
            fetch.assert_not_called()

    def test_forward_cutoff_and_receipt(self):
        from analysis.company_first_forward import results, START
        t = START + rss.timedelta(hours=2)
        def report(symbol, age):
            return dict(Company=symbol, Published=(t-rss.timedelta(minutes=age)).isoformat(),
                        Received=t.isoformat(), Source="https://example.org/a", Headline=symbol, Speaker="Trump")
        with TemporaryDirectory() as folder:
            rows = [report("NVDA",15), report("NVDA",10), report("AMD",16)]
            self.assertFalse(results(Path(folder), rows, t-rss.timedelta(seconds=1)))
            selected = results(Path(folder), rows, t)
            self.assertEqual([r["Stock"] for r in selected], ["NVDA"])
            self.assertGreater(rss.parse_timestamp(selected[0]["Entry"]), t)
            self.assertEqual(selected[0]["Status"], "Pending")

    def test_delayed_separate_from_fresh(self):
        from analysis.company_first_forward import results, DELAYED_START
        t = DELAYED_START + rss.timedelta(hours=3)
        rows = [dict(Company=s, Published=(t-rss.timedelta(seconds=age)).isoformat(),
                     Received=t.isoformat(), Source="https://example.org/a", Headline=s, Speaker="Trump")
                for s, age in [("NVDA",900), ("AMD",901), ("AMD",902), ("META",3600), ("BA",3601)]]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual([r["Stock"] for r in results(root, rows, t)], ["NVDA"])
            delayed = results(root, rows, t, delayed=True)
            self.assertCountEqual([r["Stock"] for r in delayed], ["AMD", "META"])
            for row in delayed:
                self.assertGreater(rss.parse_timestamp(row["Entry"]), t)
