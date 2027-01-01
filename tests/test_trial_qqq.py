from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.forecast_watch import publish
from finance_ai.trial_qqq import marks, midpoint, parse_timestamp, series
from finance_ai.inventory_quotes import MissingQuote


class ReferenceTests(TestCase):
    def setUp(self):
        self.end = parse_timestamp("2026-12-28T21:16Z")
        self.plan = dict(max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10)
        rows = [dict(observed_at="2026-12-28T"+stamp+"Z",execution_session="2026-12-28",
                     strategy_equity=value,control_equity=100)
                for stamp,value in [("14:36",99),("16:00",100),("20:59",101)]]
        self.snap = dict(plan=self.plan,comparison_marks=rows,report=dict(comparison_status="measured"))

    def test_delay_and_last_session_mark(self):
        self.assertEqual(marks(self.snap,parse_timestamp("2026-12-28T14:51Z")),[])
        self.assertEqual(len(marks(self.snap,self.end-timedelta(seconds=1))),1)
        self.assertEqual([r["strategy_equity"] for r in marks(self.snap,self.end)],[99,101])
        self.snap["report"]["comparison_status"]="awaiting_valuation"
        self.assertEqual(marks(self.snap,self.end),[])

    def test_invalid_quotes(self):
        for age,ask in ((16,100),(0,100),(1,101),(1,99)):
            q=dict(time=(self.end-timedelta(seconds=age)).isoformat(),bid=100,ask=ask)
            with self.assertRaises(ValueError):
                midpoint(q,self.end,self.plan)

    @patch("finance_ai.trial_qqq.boundary")
    def test_never_rebase_missing_entry(self, lookup):
        lookup.side_effect = MissingQuote("missing")
        with TemporaryDirectory() as tmp:
            self.assertEqual(series(Path(tmp),self.snap,self.end,Mock(feed="sip"),publish),([],2))
            lookup.assert_called_once()

    @patch("finance_ai.trial_qqq.boundary")
    def test_cache_replay_and_normalization(self, lookup):
        lookup.side_effect = [dict(QQQ=dict(time="2026-12-28T"+t+"Z",bid=v,ask=v))
                              for t,v in [("14:35:59",200),("20:58:59",202)]]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            points,missing = series(root,self.snap,self.end,Mock(feed="sip"),publish)
            self.assertEqual((points,missing),series(root,self.snap,self.end))
            self.assertEqual(missing,0)
            self.assertAlmostEqual(points[1]["QQQ"],1)
            self.assertAlmostEqual(points[1]["Momentum"],200/99)
            self.assertEqual(points[1]["SPY"],0)
            self.snap["comparison_marks"][0]["strategy_equity"]=100
            self.assertEqual(series(root,self.snap,self.end),([],2))
