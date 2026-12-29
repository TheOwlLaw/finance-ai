from unittest import TestCase

from analysis.selector_macro import FIRST, evaluate, forecast, guard


class MacroTests(TestCase):
    def setUp(self):
        self.days = list(range(FIRST))
        self.bars = {s:{d:{"o":100,"c":100} for d in self.days}
                     for s in ("QQQ","SPY","EFA","EEM","IEF","TLT")}

    def test_only_matured_labels(self):
        for d in self.days:
            self.bars["QQQ"][d]["o"] = 80
        self.assertAlmostEqual(forecast(self.days,self.bars),.25)
        self.bars["QQQ"][FIRST] = {"o":10,"c":999}
        self.assertAlmostEqual(forecast(self.days,self.bars),.25)

    def test_reject_bad_history(self):
        with self.assertRaises(ValueError):
            forecast(self.days[1:],self.bars)
        with self.assertRaises(ValueError):
            forecast(self.days[::-1],self.bars)
        self.bars["IEF"][0]["c"] = float("nan")
        with self.assertRaises(ValueError):
            forecast(self.days,self.bars)

    def test_future_move_changes_error_only(self):
        grid = list(range(FIRST+21))
        for series in self.bars.values():
            series.update({d:{"o":100,"c":100} for d in grid[FIRST:]})
        self.assertEqual(evaluate(grid,self.bars),({FIRST:0.0},(0.0,0.0)))
        self.bars["QQQ"][grid[-1]]["c"] = 125
        self.assertEqual(evaluate(grid,self.bars),({FIRST:0.0},(25.0,25.0)))

    def test_only_switch_below_cost_buffer(self):
        raw = {1:("QQQ",False),2:("QQQ",False),3:("DBC",False)}
        predictions = {1:-.002,2:-.003}
        self.assertEqual(guard(raw,predictions,10),{**raw,2:("SPY",False)})
        self.assertEqual(guard(raw,predictions,30),raw)
