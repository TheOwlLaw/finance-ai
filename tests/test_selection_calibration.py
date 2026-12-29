from unittest import TestCase
from analysis.selection_calibration import STEP, predict, summarize


class Model:
    names = ["QQQ"]

    def __init__(self):
        self.seen = []

    def observe(self,trend,growth):
        self.seen.append(growth["QQQ"])

    def predict(self,trend):
        return {"QQQ":(.6,.5)}


class SelectionTests(TestCase):
    def test_lag_and_threshold(self):
        models = [Model() for _ in range(STEP)]
        days = list(range(175))
        bars = {s:{i:dict(o=100,c=100 if s=="SPY" else 100+i) for i in days}
                for s in ("SPY","QQQ")}
        stream = predict(models,days,bars)
        for _ in range(25):
            next(stream)
        self.assertFalse(any(m.seen for m in models))
        row = next(stream)
        self.assertEqual(row[0],152)
        self.assertEqual(models[0].seen,[2.47])
        self.assertEqual(row[1],["QQQ","SPY"])
        self.assertEqual(summarize([row],0)[2][-1],0)
        self.assertIsNone(summarize([row],1))

    def test_tie_and_alternative(self):
        row = ("day",["DBC","SPY"],{"DBC":(.6,.5)},{"DBC":1,"SPY":1,"QQQ":1.1})
        count,names,metrics = summarize([row],0)
        self.assertEqual((count,names),(1,{"DBC":1}))
        self.assertEqual(metrics[:4],[.6,0,.36,0])
        self.assertLess(metrics[4],0)
