from unittest import TestCase
from unittest.mock import patch
from analysis.credit_threshold import target, delayed, inputs, trial
from analysis.commodity_switch import choices


class ThresholdTests(TestCase):
    def test_original_rule_and_boundary(self):
        for s in ("SPY","DBC",None):
            for equity in (-.01,0,.00247):
                for credit in (-.01,0,.01):
                    self.assertEqual(target(s,equity,credit,0),choices(s,equity,credit)["confirmed"])
        self.assertEqual(target("DBC",.00247,.004,50),"DBC")

    def test_lag_without_wraparound(self):
        picks = {1:("DBC",-.1,.1),2:("QQQ",.01,.01)}
        self.assertEqual(delayed([1,2],picks),{1:("SPY",0,0),2:picks[1]})

    @patch("analysis.credit_threshold.decisions",return_value={127:("DBC",False)})
    def test_no_same_day_data(self,_):
        bars = {s:{i:{"c":100} for i in range(127)} for s in ("SPY","IEI","HYG")}
        self.assertEqual(inputs(list(range(128)),bars,{}),{127:("DBC",0,0)})

    def test_hold(self):
        grid = list(range(42))
        bars = {s:{i:{"c":100,"o":100} for i in grid} for s in ("SPY","DBC")}
        starts,gaps = trial(grid,bars,dict.fromkeys(grid,("DBC",0,0)),0)
        self.assertEqual(starts,[0,21])
        self.assertEqual(gaps,[0,0])
