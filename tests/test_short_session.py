from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis import short_session as study


class SessionTests(TestCase):
    def test_previous_full_day(self):
        rows = [dict(date=d, open="09:30", close=c) for d, c in
                [("2025-11-26", "16:00"), ("2025-11-28", "13:00")]]
        self.assertEqual(study.pairs(rows), [("2025-11-26", "2025-11-28")])
        with self.assertRaises(ValueError):
            study.pairs(rows[::-1])

    def test_end_exclusive(self):
        seen = []
        def fetch(m):
            seen.append(m)
            return dict(error="missing")
        self.assertEqual(study.first(fetch), (None, None))
        self.assertEqual(seen, list(range(35, 45)))

    def test_stale_and_missing_rechecks(self):
        plan = dict(max_quote_age_seconds=15, max_spread_bps=15)
        quote = dict(t="2025-11-28T14:34:59Z", bp=100, ap=100.01)
        with TemporaryDirectory() as tmp, patch.object(study, "ROOT", Path(tmp)), \
                patch.object(study, "quotes", return_value=[quote]) as source:
            self.assertEqual(study.replay(None, "2025-11-28", plan), 10)
            self.assertEqual(study.replay(None, "2025-11-28", plan), 10)
            self.assertEqual(source.call_count, 2)
            source.return_value = []
            self.assertEqual(study.replay(None, "2025-11-26", plan), 0)
