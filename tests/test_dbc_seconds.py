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
