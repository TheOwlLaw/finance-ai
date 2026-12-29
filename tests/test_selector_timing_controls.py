from unittest import TestCase
from collections import Counter
from analysis.selector_timing_controls import matched,turnover,resolve,compare


class Timing(TestCase):
    def test_cash_is_not_a_trade(self):
        self.assertEqual(turnover([None,"QQQ","QQQ",None,"SPY","QQQ"]),6)
        self.assertEqual(turnover([None,None]),0)

    def test_exposure_and_costs(self):
        path = ["SPY","QQQ","QQQ","DBC",None,"SPY"]
        alternatives = list(matched(path))
        self.assertTrue(alternatives)
        for other in alternatives:
            self.assertEqual(Counter(path),Counter(other))
            self.assertEqual(turnover(path),turnover(other))
            self.assertNotEqual(path,other)

    def test_timing_uses_current_leader(self):
        self.assertEqual(resolve(["Momentum","QQQ","Momentum"],["GLD","DBC",None]),["GLD","QQQ",None])
        with self.assertRaises(ValueError):
            resolve(["Momentum"],[])

    def test_constant_strategy(self):
        days = [f"{2020+i//21}-{i%21+1:02d}" for i in range(63)]
        bars = {s:{d:dict(o=1,c=1) for d in days} for s in ("SPY","QQQ")}
        a,b,lag,omit = compare(days,bars,["QQQ"]*3,[None]*3,10)
        self.assertIsNone(a)
        self.assertAlmostEqual(b[1],0)
        self.assertAlmostEqual(lag,0)
        self.assertAlmostEqual(omit,0)
