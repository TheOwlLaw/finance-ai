from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from analysis.selector_retry import retry, MissingQuote


class RetryTests(TestCase):
    def setUp(self):
        self.market = SimpleNamespace(feed="sip")
        self.session = {"date":"2026-12-29","open":"09:30"}
        self.plan = dict(entry_window_start_minutes_after_open=5,entry_window_end_minutes_after_open=15,
                         max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10)

    @patch("analysis.selector_retry.sleep")
    @patch("analysis.selector_retry.boundary")
    def test_first_valid_full_group_and_reuse(self, fetch, sleep):
        quotes = {"DBC":{},"SPY":{}}
        fetch.side_effect = [MissingQuote("skew"),quotes]
        with TemporaryDirectory() as folder:
            for _ in range(2):
                self.assertEqual(retry(self.market,self.session,set(quotes),self.plan,Path(folder)),(7,quotes))
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(fetch.call_args.args[-1],["DBC","SPY"])
            self.assertEqual(fetch.call_args.args[1].minute,37)
            with self.assertRaises(ValueError):
                retry(self.market,self.session,{"QQQ"},self.plan,Path(folder))

    @patch("analysis.selector_retry.sleep")
    @patch("analysis.selector_retry.boundary")
    def test_cutoff_excluded(self, fetch, sleep):
        fetch.side_effect = MissingQuote("crossed")
        with TemporaryDirectory() as folder:
            self.assertEqual(retry(self.market,self.session,{"QQQ"},self.plan,Path(folder)),(None,{}))
            self.assertEqual([c.args[1].minute for c in fetch.call_args_list],list(range(36,45)))
