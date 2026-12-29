from unittest import TestCase
from unittest.mock import patch
from analysis import selector_matched as m


class MatchedTests(TestCase):
    def test_dates_and_benchmark(self):
        plan = dict(strategy=dict(rebalance_sessions=1), evaluation_sessions=1, cost_bps_each_fill=10)
        row = dict(start="b",end="b",net=2,SPY=1,QQQ=0)
        books = dict(base=dict(net=.02),spy=dict(net=.01))
        with patch.object(m,"calls",return_value={"b":("DBC",False)}), patch.object(
                m,"outcomes",return_value=[row]),patch.object(m,"simulate",return_value=books) as run:
            result = m.compare(["a","b"],{},plan)
            run.assert_called_once_with(["b"],{},{"b":("DBC",False)},10)
            self.assertEqual(result["pairs"]["Selector vs momentum"]["ties"],100)
            self.assertEqual(result["pairs"]["Momentum vs SPY"]["median_pp"],1)
            row["SPY"] = 2
            with self.assertRaises(ValueError):
                m.compare(["a","b"],{},plan)
            row.update(SPY=1,end="c")
            with self.assertRaises(ValueError):
                m.compare(["a","b"],{},plan)
