from pathlib import Path
from unittest import TestCase

from analysis.dal_owner import PIN, score, load, digest


class OwnerTest(TestCase):
    def test_pin(self):
        item = load(Path("analysis/dal_owner_registration.json"))
        self.assertEqual(digest(item), PIN)
        self.assertFalse(item["plan"]["orders"])
        self.assertEqual(len(item["calendar"]), 5)

    def test_compare_both(self):
        prices = {s: {"a": {"o": 100}, "b": {"c": c}}
                  for s, c in (("DAL", 101), ("JETS", 102), ("SPY", 100))}
        result = score(["a", "b"], prices, 10)
        self.assertAlmostEqual(result["excess"]["SPY"], .01 * 9990 / 10010)
        self.assertLess(result["excess"]["JETS"], 0)
        self.assertLess(result["stress_excess"]["SPY"], result["excess"]["SPY"])
