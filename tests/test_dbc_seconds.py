from datetime import datetime, timedelta, timezone
from unittest import TestCase

from analysis.dbc_seconds import sample, combine, missed


class EntrySeconds(TestCase):
    def test_no_future_quotes_or_stale_carry(self):
        now = datetime(2026, 12, 21, 14, 35, tzinfo=timezone.utc)
        quote = dict(t=now.isoformat(), bp=100, ap=100.01, bs=1, **{"as": 1})
        flags = list(sample([quote], now, 17, 15, 15))
        self.assertEqual(flags, ["stale"] + [now]*15 + ["stale"])
        self.assertEqual(list(sample([dict(quote, ap=101)], now, 2, 15, 15))[-1], "wide")

    def test_skew_and_start_offsets(self):
        now = datetime.now(timezone.utc)
        flags = list(combine([now]*4, [now-timedelta(seconds=11), now, "wide", now], 10))
        self.assertEqual(flags, ["skew", "pass", "SPY wide", "pass"])
        self.assertEqual(missed(flags, 2), 1)
        self.assertEqual(missed(flags, 1), 0)

    def test_feed_caches_cannot_mix(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from analysis.dbc_seconds import collect
        start = datetime(2026, 12, 14, 14, 35, tzinfo=timezone.utc)
        with TemporaryDirectory() as folder, patch("analysis.dbc_seconds.ROOT", Path(folder)):
            market = Mock()
            for feed in ("sip", "iex"):
                market.feed = feed
                market._get.return_value = {"quotes": [{"feed": feed}]}
                self.assertEqual(collect(market, start, 600, 15, "DBC"), [{"feed": feed}])
                self.assertIn("feed=" + feed, market._get.call_args.args[0])
            market.feed = "sip"
            self.assertEqual(collect(market, start, 600, 15, "DBC"), [{"feed": "sip"}])
            self.assertEqual(market._get.call_count, 2)
