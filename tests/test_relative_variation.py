from unittest import TestCase
from analysis.relative_variation import signal, samples, discrimination


class Variation(TestCase):
    strategy = dict(kind="momentum",lookback=3,symbols=["SPY","DBC"])

    def pick(self,values):
        return signal({"SPY":[1]*4,"DBC":values},self.strategy)

    def test_same_endpoints_different_path(self):
        smooth = self.pick([1,1.1,1.2,1.3])
        choppy = self.pick([1,1.8,.9,1.3])
        self.assertAlmostEqual(smooth["gap"],choppy["gap"])
        self.assertEqual((smooth["filtered"],choppy["filtered"]),("DBC","SPY"))

    def test_preserve_cash(self):
        self.assertIsNone(self.pick([1,1,1,.8])["filtered"])

    def test_bad_input(self):
        for values in ([1,2,3],[1,0,1,1],[1,1,float("nan"),1]):
            with self.assertRaises(ValueError):
                self.pick(values)

    def test_entry_close_excluded(self):
        days = [str(i).zfill(10) for i in range(26)]
        bars = {s:{d:dict(o=1,c=1) for d in days} for s in self.strategy["symbols"]}
        for day,price in zip(days,[1,1.1,1.2,1.3,.1]):
            bars["DBC"][day]["c"] = price
        row, = samples(days,bars,self.strategy)
        self.assertEqual(row[2]["filtered"],"DBC")
        self.assertEqual(discrimination([row])["paired"],0)
