from datetime import datetime, timedelta
from unittest import TestCase

from analysis.cluster_hours import NY, evaluate


class ClusterHours(TestCase):
    when = datetime(2026, 12, 21, 10, 30, tzinfo=NY)

    def quote(self, lag=1, ask=100.01):
        return {"t":(self.when-timedelta(seconds=lag)).isoformat(),
                "bp":100, "ap":ask, "bs":1, "as":1}

    def test_separate_missing_and_spread(self):
        self.assertEqual(evaluate({"SPY": self.quote(), "CLNE":self.quote(ask=101)}, self.when),
                         ("spread", "unavailable"))

    def test_both_and_stale(self):
        records = {s:self.quote() for s in ("SPY","CLNE","FMAO")}
        self.assertEqual(evaluate(records,self.when),("pass","pass"))
        records["FMAO"] = self.quote(16)
        with self.assertRaises(ValueError):
            evaluate(records,self.when)

    def test_missing_control(self):
        self.assertEqual(evaluate({},self.when), ("benchmark","benchmark"))
