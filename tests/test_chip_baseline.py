from unittest import TestCase

from analysis.chip_baseline import FUNDS, blocks, matched, summarize


class HistoricalBaseline(TestCase):
    def setUp(self):
        self.days = list(range(38))
        self.prices = {s: {d: {"o": 100, "c": 100} for d in self.days} for s in FUNDS}

    def test_blocks_anchor_at_cutoff(self):
        rows = list(blocks(self.days, self.prices))
        self.assertEqual(len(rows), 7)
        self.assertEqual((rows[0]["first"], rows[-1]["last"]), (33, 7))
        self.assertEqual(summarize(rows)["hits"], 0)
        self.assertEqual(next(blocks(self.days, self.prices, 1))["last"], 36)

    def test_skip_alert_and_exclude_target(self):
        self.prices["NVDA"][5]["c"] = 50
        self.prices["NVDA"][10]["c"] = 90
        rows = matched(self.days, self.prices, 3)
        self.assertEqual([(r["first"], r["last"]) for r in rows],
                         [(6, 10), (17, 21), (28, 32)])
        self.assertEqual(summarize(rows)["hits"], 1)
        with self.assertRaises(ValueError):
            matched(self.days, self.prices, 4)
