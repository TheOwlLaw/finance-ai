from datetime import datetime, timedelta, timezone
import sqlite3
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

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
        with patch("finance_ai.news_only.utc_now", return_value=stamp):
            for expected in [("TimeoutError", 0), ("ok", 1), ("ok", 4)]:
                self.assertEqual(poll(db, "purchase", adapter), expected)
        initialize(db)
        self.assertEqual(dict(db.execute("SELECT title,timing FROM timing_review")),
                         dict(a="baseline", b="within_six_hours", c="late", d="index_time", e="unknown"))
        self.assertEqual(db.execute("SELECT source_time FROM headlines WHERE title='a'").fetchone()[0],
                         (stamp-timedelta(hours=1)).isoformat())

    def test_interrupted_polls_cannot_establish_baseline(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        initialize(db)
        now = datetime(2026, 12, 23, 20, tzinfo=timezone.utc)
        for elapsed, receipt in [(600, 1), (-1, 0), (1, 2), (1, -1)]:
            adapter = Mock()
            adapter.fetch.return_value = [SimpleNamespace(retrieved_at=now+timedelta(seconds=receipt))]
            with patch("finance_ai.news_only.utc_now", side_effect=[now, now+timedelta(seconds=elapsed)]):
                self.assertEqual(poll(db, "purchase", adapter), ("interrupted", 0))
        self.assertEqual(db.execute("SELECT count(*) FROM headlines").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT count(*) FROM polls WHERE status='interrupted'").fetchone()[0], 4)

    def test_detached_watch_runs_both_queries_without_stdout(self):
        import tempfile
        from finance_ai.news_only import main
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict('os.environ', {}, clear=True),
            patch('sys.argv', ['collector', folder, '--watch']),
            patch('finance_ai.news_only.poll', return_value=('ok', 0)) as fetch,
            patch('finance_ai.news_only.time.sleep', side_effect=[None, StopIteration]),
            patch('builtins.print', side_effect=BrokenPipeError),
        ):
            with self.assertRaises(StopIteration):
                main()
            self.assertEqual([call.args[1] for call in fetch.call_args_list], ['purchase', 'endorsement'])
