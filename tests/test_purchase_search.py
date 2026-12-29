from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from analysis.purchase_search import candidates


class SearchTest(TestCase):
    now = datetime(2026,12,26,15,tzinfo=timezone.utc)
    title = "Rep. Jane Doe Buys Shares of Example (NYSE:ABC) - MarketBeat"

    def item(self, hours):
        return SimpleNamespace(title=self.title, published_at=self.now-timedelta(hours=hours),
                               retrieved_at=self.now, canonical_url="https://example.org")

    def test_missing_future_and_expired(self):
        missing = self.item(1)
        missing.published_at = None
        self.assertEqual(candidates([missing,self.item(-1),self.item(169)],set(),self.now),{})

    def test_duplicate_and_actual_receipt(self):
        row = self.item(48)
        hits = candidates([row,row], {self.title}, self.now)
        self.assertEqual(len(hits),1)
        self.assertTrue(hits[self.title]["archived"])
        self.assertFalse(hits[self.title]["fresh"])
        self.assertEqual(hits[self.title]["received"], self.now.isoformat())
        self.assertTrue(candidates([self.item(6)],set(),self.now)[self.title]["fresh"])

    def test_first_poll_and_repeated_coverage(self):
        from analysis.purchase_search import compare_first, QUERIES
        def poll(hour, general, focused):
            now = self.now + timedelta(hours=hour)
            sample = dict(anchor=now.isoformat(), searches={})
            for label, names in (("general", general), ("focused", focused)):
                hits = {t:dict(published=self.now.isoformat(), received=now.isoformat()) for t in names}
                sample["searches"][label] = dict(query=QUERIES[label]+" when:7d", hits=hits)
            return sample
        result = compare_first([poll(8,"abcd","abc"),poll(1,"ac","ab"),poll(2,"ab","a")])
        self.assertEqual(result,dict(total=4,late=1,same_poll=1,focused_first=1,
                                    general_first=1,focused_only=0,general_only=0))

    def test_hourly_restart_and_expiry(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from analysis.purchase_search import hourly
        from analysis.forecast_watch import publish
        with TemporaryDirectory() as folder, patch("analysis.purchase_search.run",
                side_effect=lambda path: publish(path,dict(ok=True))) as run:
            self.assertEqual(hourly(Path(folder),self.now),"captured")
            self.assertEqual(hourly(Path(folder),self.now+timedelta(minutes=10)),"recorded")
            self.assertEqual(hourly(Path(folder),self.now+timedelta(days=40)),"ended")
            run.assert_called_once()

    def test_closed_hours_and_bad_archive(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from analysis.forecast_watch import publish
        from analysis.purchase_search import coverage, QUERIES
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertIsNone(coverage(root,self.now))
            folder = root/"research_runs/purchase-search"
            for i in (0,2):
                anchor = self.now + timedelta(hours=i)
                path = folder/anchor.strftime("hour-%Y%m%dT%HZ.json")
                publish(path, dict(anchor=anchor.isoformat(), searches={
                    k:dict(query=q+" when:7d", hits={}) for k,q in QUERIES.items()}))
            with self.assertRaises(ValueError):
                coverage(root,self.now)
            result = coverage(root,self.now+timedelta(hours=3,minutes=59))
            self.assertEqual(result["missing"],[self.now+timedelta(hours=1)])
            self.assertEqual(result["polls"],2)
            self.assertEqual(result["restored"],1)
            self.assertEqual(coverage(root,self.now+timedelta(hours=4))["restored"],0)
            path.write_text("{}")
            with self.assertRaises(KeyError):
                coverage(root,self.now+timedelta(hours=4))

    def test_timing_separates_backlog_gaps_and_search_delay(self):
        from analysis.purchase_search import QUERIES, compare_first
        def poll(hour, hits):
            stamp = (self.now + timedelta(hours=hour)).isoformat()
            return dict(anchor=stamp, searches={k:dict(query=q+" when:7d", hits={
                name:dict(received=stamp, published=(self.now+timedelta(hours=pub)).isoformat())
                for name,pub in hits.items()}) for k,q in QUERIES.items()})
        rows = [poll(12,dict(old=-7,gap=1,slow=-6,edge=6)),poll(0,{}),poll(14,dict(edge=6))]
        counts, timing = compare_first(rows, opportunities=True)
        self.assertEqual(counts["total"],4)
        self.assertEqual(timing,dict(backlog=1,no_poll=1,late_with_poll=1,timely=1))

    def test_blind_time_counts_only_elapsed_windows(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from analysis.forecast_watch import publish
        from analysis.purchase_search import coverage, QUERIES
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for offset in (0,10):
                anchor = self.now+timedelta(hours=offset)
                path = root/"research_runs/purchase-search"/anchor.strftime("hour-%Y%m%dT%HZ.json")
                publish(path,dict(anchor=anchor.isoformat(), searches={
                    k:dict(query=q+" when:7d",hits={}) for k,q in QUERIES.items()}))
            result = coverage(root,self.now+timedelta(hours=18))
            self.assertEqual(result["blind_seconds"],6*3600)
            self.assertEqual(result["mature_seconds"],12*3600)

    def test_future_receipt_rejected(self):
        from analysis.purchase_search import compare_first,QUERIES
        hit = dict(published=self.now.isoformat(),received=(self.now+timedelta(seconds=1)).isoformat())
        sample = dict(anchor=self.now.isoformat(),searches={
            k:dict(query=q+" when:7d",hits={"row":hit}) for k,q in QUERIES.items()})
        with self.assertRaises(ValueError):
            compare_first([sample],as_of=self.now)
