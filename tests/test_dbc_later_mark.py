from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

from analysis.dbc_later_mark import later


class LaterMarkTests(TestCase):
    def setUp(self):
        self.start = datetime(2022, 5, 5, 13, 45, tzinfo=timezone.utc)
        self.plan = dict(max_quote_age_seconds=15, max_spread_bps=15, max_mark_skew_seconds=10)

    def quote(self, offset, ask=100.01):
        return dict(t=(self.start+timedelta(seconds=offset)).isoformat(),
                    bp=100, ap=ask, bs=1, **{"as": 1})

    @patch("analysis.dbc_later_mark.collect")
    def test_skips_wide_block_and_checks_pair_before_close(self, collect):
        collect.side_effect = [[self.quote(-1, 101)], [self.quote(599)], [self.quote(600)]]
        stamp, quotes, block = later(None, self.start, self.start+timedelta(seconds=602), self.plan)
        self.assertEqual(stamp, self.start+timedelta(seconds=601))
        self.assertEqual(list(block), [1])
        self.assertEqual(quotes["SPY"], self.quote(600))
        self.assertEqual([c.args[4] for c in collect.call_args_list], ["DBC", "DBC", "SPY"])
        self.assertTrue(all(c.kwargs["separate_window"] for c in collect.call_args_list))

    @patch("analysis.dbc_later_mark.collect")
    def test_no_close_or_stale_quotes(self, collect):
        collect.side_effect = [[self.quote(-16), self.quote(1)]]
        self.assertIsNone(later(None, self.start, self.start+timedelta(seconds=2), self.plan))

    def test_polling_phases_count_once(self):
        from analysis.dbc_later_mark import phase_hits
        self.assertEqual(phase_hits([2, 62, 122, 125], 60), 2)
        self.assertEqual(phase_hits([], 60), 0)
        with self.assertRaises(ValueError):
            phase_hits([0], 0)
