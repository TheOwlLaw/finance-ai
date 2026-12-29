from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from analysis.selector_daily import replay, due, MissingQuote, NAMES


class DailySelectorTests(TestCase):
    def setUp(self):
        self.days = ["2026-12-29","2026-12-30"]
        self.now = due(self.days[-1])
        self.plan = dict(entry_window_start_minutes_after_open=5,entry_window_end_minutes_after_open=15,
                         max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10,cost_bps_each_fill=10)
        self.market = SimpleNamespace(feed="sip")

    @patch("analysis.selector_daily.boundary")
    def test_first_valid_ask_and_no_substitution(self, fetch):
        def quotes(market,at,limits,names):
            if at.minute==35 or at.day==30:
                raise MissingQuote("spread")
            price = 100 if at.hour==9 else 105
            return {s:dict(time=at.replace(second=54).isoformat() if at.hour!=9 else
                           at.replace(minute=35,second=59).isoformat(),bid=price,ask=price+.01) for s in NAMES}
        fetch.side_effect = quotes
        with TemporaryDirectory() as folder:
            args = Path(folder),self.days,self.plan,self.now
            status,rows = replay(*args,self.market)
            self.assertIn("09:36",status)
            self.assertAlmostEqual(rows[0]["QQQ (%)"],100*(105*.999/(100.01*1.001)-1))
            self.assertEqual(rows[1]["Status"],"Failed quote checks")
            self.assertEqual(replay(*args),(status,rows))
            self.assertEqual(fetch.call_count,4)

    @patch("analysis.selector_daily.boundary",side_effect=MissingQuote("missing"))
    def test_delay_and_cutoff(self,fetch):
        with TemporaryDirectory() as folder:
            args = Path(folder),self.days,self.plan
            replay(*args,self.now.replace(day=29,hour=9,minute=50),self.market)
            fetch.assert_not_called()
            self.assertEqual(replay(*args,self.now,self.market),("No qualifying entry",[]))
            self.assertEqual(fetch.call_count,10)
