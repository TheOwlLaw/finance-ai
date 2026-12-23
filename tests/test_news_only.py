from datetime import datetime, timedelta, timezone
import sqlite3
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from finance_ai.news_only import check_environment, initialize, poll


class NewsOnlyTests(TestCase):
    def test_no_broker_environment(self):
        check_environment({"PATH": "bin"})
        for name in ("ALPACA_API_KEY", "apca_api_secret_key"):
            with self.assertRaises(RuntimeError):
                check_environment({name: "unused"})

    def test_first_success_receipt_and_source_time(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        initialize(db)
        stamp = datetime(2026, 12, 23, 20, tzinfo=timezone.utc)
        def make(key, hours, rss=True):
            return SimpleNamespace(canonical_url="https://example.org/"+key, title=key,
                                   retrieved_at=stamp, published_at=stamp-timedelta(hours=hours),
                                   source_metadata={"transport": "google_news_rss_fallback"} if rss else {})
        adapter = Mock()
        adapter.fetch.side_effect = [TimeoutError(), [make("a", 1)],
            [make("a", 0), make("b", 6), make("c", 7), make("d", 1, False), make("e", -1)]]
        for expected in [("TimeoutError", 0), ("ok", 1), ("ok", 4)]:
            self.assertEqual(poll(db, "purchase", adapter), expected)
        initialize(db)
        self.assertEqual(dict(db.execute("SELECT title,timing FROM timing_review")),
                         dict(a="baseline", b="within_six_hours", c="late", d="index_time", e="unknown"))
        self.assertEqual(db.execute("SELECT source_time FROM headlines WHERE title='a'").fetchone()[0],
                         (stamp-timedelta(hours=1)).isoformat())
