from unittest import TestCase
from datetime import timedelta
from analysis.news_break_even import n, measure, summarize


class FeeTests(TestCase):
    def setUp(self):
        day = dict(date="2026-12-28",open="09:30",close="16:00")
        t = n.stamp(day,"open")+94*n.MIN
        bars = {s:[dict(t=(t+i*n.MIN).isoformat(),o=100) for i in range(6)]
                for s in ("SPY","COST","LMT")}
        for s in ("COST","LMT"):
            bars[s][-1]["o"] = 101
        def quote(i,p):
            return dict(t=(t+i*n.MIN-timedelta(seconds=1)).isoformat(),bp=p,ap=p,bs=1,**{"as":1})
        raw = dict(first={s:quote(50,100) for s in bars},last={s:quote(80,100) for s in bars})
        raw["last"]["COST"] = quote(80,100.1)
        self.data = dict(day=day,bars=bars,quotes=raw)

    def test_break_even_reconciles(self):
        row = measure(self.data,"COST")
        fee = row["fee"]/10000
        self.assertAlmostEqual(100.1*(1-fee)/(1+fee),100)
        self.assertLess(row["net"],0)
        self.assertGreater(row["cross"],0)

    def test_missing_minutes_and_quotes(self):
        for s in ("COST","LMT"):
            del self.data["bars"][s][2]
        self.assertEqual(measure(self.data,"COST")["status"],"missing")
        self.assertEqual(measure(self.data,"LMT")["status"],"measured")
        del self.data["quotes"]["last"]["SPY"]
        self.assertEqual(measure(self.data,"LMT")["status"],"unpaired")

    def test_no_observations_not_zero(self):
        self.assertNotIn("net",summarize([dict(status="unpaired")]))
