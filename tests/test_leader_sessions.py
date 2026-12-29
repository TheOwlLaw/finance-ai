from unittest import TestCase
from analysis.leader_sessions import decisions, signals, trials


class SessionTests(TestCase):
    def test_compound_and_no_future_open(self):
        days = list(range(128))
        plan = dict(symbols=["DBC","SPY"],kind="momentum",lookback=126)
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in plan["symbols"]}
        bars["DBC"][126] = dict(o=90,c=108)
        bars["DBC"][127] = dict(o=200,c=1)
        rows = dict(signals(days,bars,plan))
        symbol,(night,regular) = rows[127]
        self.assertEqual(symbol,"DBC")
        self.assertAlmostEqual(night,-10)
        self.assertAlmostEqual(regular,20)
        self.assertEqual(decisions(rows)[127],("DBC",True))

    def test_cash_and_spy_preserved(self):
        rows = decisions({1:(None,None),2:("SPY",None),3:("DBC",(1,2))})
        self.assertFalse(any(flag for s,flag in rows.values()))

    def test_identical_trial_legs(self):
        days = list(range(126))
        bars = {"SPY":{d:dict(o=100,c=100) for d in days}}
        self.assertEqual(trials(days,bars,{d:("SPY",False) for d in days},10),[(0.,0),(0.,0)])
