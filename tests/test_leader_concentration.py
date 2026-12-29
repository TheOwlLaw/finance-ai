import unittest
from analysis.leader_concentration import concentration, calls


class LeaderConcentrationTests(unittest.TestCase):
    def test_paired_trimming(self):
        spy = [100]*127
        asset = [100]*121+[110,121,133.1,121,110,100]
        raw,trim,both = concentration(asset,spy)
        self.assertAlmostEqual(raw,0)
        self.assertAlmostEqual(trim,1/1.331-1)
        self.assertAlmostEqual(both,0)
        self.assertEqual(concentration(asset,asset),(0,0,0))

    def test_entry_close_excluded(self):
        days = list(range(128))
        bars = {s:{d:{"c":100} for d in days} for s in ("SPY","DBC")}
        bars["DBC"][127]["c"] = 200
        records = dict(calls(days,bars,dict(lookback=126,symbols=list(bars),kind="momentum")))
        self.assertIsNone(records[127][0])
        self.assertEqual(records[None][0],"DBC")

    def test_invalid_history(self):
        with self.assertRaises(ValueError):
            concentration([100]*126,[100]*127)
        with self.assertRaises(ValueError):
            concentration([100]*126+[0],[100]*127)
