from unittest import TestCase
from analysis.form4_rejected_moves import score


class RejectedTests(TestCase):
    def setUp(self):
        self.dates = [f"2026-12-{i:02}" for i in (11,14,15,16,17,18)]
        self.raw = {s:[dict(o=100,c=p,t=d+"T14:30Z") for d in self.dates]
                    for s,p in [("SPY",101),("ABC",99),("XYZ",103)]}

    def check(self):
        return score(self.dates[-1],self.dates[:-1],["ABC","XYZ"],self.raw)

    def test_same_symbols_and_prior_only(self):
        self.raw["ABC"][-1]["c"] = 105
        self.raw["XYZ"].pop(0)
        row = self.check()
        self.assertEqual(row["missing"],["XYZ"])
        self.assertEqual(row["wins"],1)
        self.assertAlmostEqual(row["gap"],4)
        self.assertAlmostEqual(row["change"],6)

    def test_absence_is_not_a_cash_return(self):
        del self.raw["ABC"],self.raw["XYZ"]
        self.assertIsNone(self.check()["gap"])
        self.raw["SPY"].pop()
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_price_rejected(self):
        self.raw["ABC"].append(self.raw["ABC"][0])
        with self.assertRaises(ValueError):
            self.check()
