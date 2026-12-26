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
