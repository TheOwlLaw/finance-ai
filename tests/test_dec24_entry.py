from datetime import timedelta
from unittest import TestCase

from analysis.dec24_entry import NAMES, OFFSETS, OPEN, prices, replay


class EntryReplayTests(TestCase):
    def setUp(self):
        self.daily = {s:[dict(t="2026-12-24T05:00:00Z", o=100., c=100., l=90., h=110.)] for s in NAMES}
        self.minutes = {s:[dict(t=(OPEN+timedelta(minutes=i)).isoformat(),o=100.) for i in OFFSETS]
                        for s in NAMES}

    def test_all_symbols_shift_together_and_preserve_score(self):
        for rows in self.minutes.values():
            rows[0]["o"] = 95.
        quotes = prices(self.minutes, self.daily)
        raw = {s:self.daily[s] for s in ("SPY","FXI")}
        result = replay("fxi",raw,quotes)
        self.assertAlmostEqual(result["mean"], -0.1)
        self.assertEqual(raw["SPY"][0]["o"], 100.)
        basket = {s:self.daily[s] for s in NAMES if s != "FXI"}
        quotes["SPY"][6] = 105.
        self.assertEqual(replay("targets",basket,quotes)["wins"],1)

    def test_incomplete_duplicate_and_bad_prices(self):
        rows = self.minutes["SPY"]
        last = rows.pop()
        with self.assertRaises(ValueError):
            prices(self.minutes,self.daily)
        for bad in (rows[0], dict(last, o=float("nan")), dict(last, o=111.)):
            rows.append(bad)
            with self.assertRaises(ValueError):
                prices(self.minutes,self.daily)
            rows.pop()
