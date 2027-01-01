from unittest import TestCase
from analysis.rotation_buffer import pick, schedules, trials


class BufferTest(TestCase):
    strategy = dict(kind="momentum",lookback=126,symbols=["A","B"])

    def test_close_noisy_challenger(self):
        a = [100]*126+[101]
        b = [100]+[102,98]*62+[100,101.1]
        self.assertEqual(pick(dict(A=a,B=b),self.strategy,None),"B")
        self.assertEqual(pick(dict(A=a,B=b),self.strategy,"A"),"A")
        b[-1] = 120
        self.assertEqual(pick(dict(A=a,B=b),self.strategy,"A"),"B")

    def test_no_retention_when_flat_or_negative(self):
        a = [100]*127
        b = [100]+[102,98]*62+[100,100.1]
        self.assertEqual(pick(dict(A=a,B=b),self.strategy,"A"),"B")
        b[-1] = 99
        self.assertIsNone(pick(dict(A=a,B=b),self.strategy,"A"))

    def test_no_entry_close_and_independent_windows(self):
        days = list(range(253))
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("A","B","SPY")}
        bars["A"][126]["c"] = 101
        bars["B"][127]["c"] = 130
        base,alt = schedules(days,bars,self.strategy,0)
        self.assertEqual(base[127],("A",False))
        self.assertEqual(base[127],alt[127])
        self.assertEqual([r["date"] for r in trials(days,bars,self.strategy)],[190,127])
