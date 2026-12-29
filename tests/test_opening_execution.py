from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from analysis.opening_execution import DELAY, effects, lookup


class OpeningExecution(TestCase):
    def test_signed_contributions_telescope(self):
        prices = [20, 21, 19, 19.5, 20.5]
        self.assertEqual(list(effects(prices, 2, 200, "strategy").values()), [-1, 2, -.5, -1])
        self.assertEqual(sum(effects(prices, 2, 200, "control").values()), .5)
        with self.assertRaises(ValueError):
            effects(prices, float("nan"), 100, "control")

    def test_delayed_boundary_and_replay(self):
        at = datetime(2026, 12, 29, 14, 35, tzinfo=timezone.utc)
        market = Mock(feed="sip")
        plan = dict(max_quote_age_seconds=15, max_spread_bps=15, max_mark_skew_seconds=5)
        def serve(age):
            market._get.return_value = {"quotes": [dict(t=(at-timedelta(seconds=age)).isoformat(),
                                                        bp=30, ap=30.01, bs=20, **{"as": 30})]}
        with TemporaryDirectory() as tmp:
            args = Path(tmp), market, "DBC", at, plan
            with self.assertRaises(ValueError):
                lookup(*args, at)
            market._get.assert_not_called()
            serve(0)
            from finance_ai.inventory_quotes import MissingQuote
            with self.assertRaises(MissingQuote):
                lookup(*args, at+DELAY)
            serve(.75)
            result = lookup(*args, at+DELAY)
            self.assertAlmostEqual(result[0], 30.005)
            self.assertEqual(result[1], .75)
            market._get.reset_mock()
            self.assertEqual(lookup(*args, at+DELAY), result)
            market._get.assert_not_called()
