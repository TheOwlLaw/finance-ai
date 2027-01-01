from unittest import TestCase
from analysis.relative_learning import Learner, pick, replay


class LearningTests(TestCase):
    def test_shrinkage_and_threshold(self):
        model = Learner(["QQQ","SPY"])
        self.assertEqual(model.predict(False)["QQQ"], (.5,.5))
        model.observe(True, {"SPY":1,"QQQ":1.1})
        a,b = model.predict(True)["QQQ"]
        self.assertGreater(a,b)
        self.assertEqual(model.predict(False)["QQQ"],(b,b))
        self.assertEqual(pick({"QQQ":(.55,.56)},0),"SPY")

    def test_signal_precedes_current_returns(self):
        days = list(range(169))
        bars = {s:{d:dict(o=1,c=1) for d in days} for s in ("SPY","QQQ")}
        bars["QQQ"][147]["c"] = 2
        model = Learner(list(bars))
        first, second = replay(model,days,bars,days[127:],21)
        self.assertEqual(first[1],("SPY","SPY"))
        self.assertEqual(first[2],(.25,.25))
        self.assertEqual(second[1],("QQQ","SPY"))
        self.assertEqual(model.count["QQQ"],2)
        with self.assertRaises(ValueError):
            list(replay(model,days,bars,days[128:],21))
