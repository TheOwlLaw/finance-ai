from unittest import TestCase
from analysis.equity_gate import EQUITIES, weak, evaluate


class EquityGateTests(TestCase):
    def setUp(self):
        self.days = list(range(65))
        self.bars = {s:{i:dict(c=100) for i in self.days} for s in EQUITIES}

    def test_requires_spy_and_two_others(self):
        for s in EQUITIES[1:]:
            self.bars[s][63]["c"] = 90
        self.assertFalse(weak(self.days,self.bars,64))
        self.bars["SPY"][63]["c"] = 99
        self.bars["EFA"][63]["c"] = 100
        self.assertTrue(weak(self.days,self.bars,64))
        self.bars["EEM"][63]["c"] = 100
        self.assertFalse(weak(self.days,self.bars,64))

    def test_entry_close_unavailable(self):
        for s in EQUITIES:
            del self.bars[s][64]
        self.assertFalse(weak(self.days,self.bars,64))
        with self.assertRaises(ValueError):
            weak(self.days,self.bars,63)
        self.bars["SPY"][0]["c"] = float("nan")
        with self.assertRaises(ValueError):
            weak(self.days,self.bars,64)

    def test_spy_matches_benchmark_after_costs(self):
        grid = ["2024-12-31","2025-01-02","2025-01-03"]
        bars = {"SPY":{d:dict(o=100,c=110) for d in grid}}
        result = evaluate(grid,bars,dict.fromkeys(grid,"SPY"),2,30)
        self.assertEqual(result["relative"],0)
        self.assertEqual(result["wins"],0)
        self.assertEqual(result["trades"],2)
