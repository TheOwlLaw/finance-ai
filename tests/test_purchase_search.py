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
