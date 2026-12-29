from unittest import TestCase
from analysis.dec29_premarket import BASE,TIMES,OPEN,evaluate,timedelta


class PremarketTests(TestCase):
    def setUp(self):
        self.at = TIMES[0]
        self.now = self.at+timedelta(minutes=16)
        def quotes(t):
            return {s:dict(bid=100,ask=100.01,time=(t-timedelta(seconds=1)).isoformat())
                    for s in ("SPY","QQQ","DBC")}
        self.record = dict(first=quotes(BASE),last=quotes(self.at),at=self.at.isoformat(),checked=self.now.isoformat())

    def test_ambiguity_and_missing_data(self):
        self.record["last"]["DBC"] = None
        rows = evaluate(self.record,self.at,self.now)
        self.assertEqual(rows[0]["Relative to SPY"],"Overlapping spreads")
        self.assertNotIn("Low (pp)",rows[1])

    def test_spread_bounds_and_skew(self):
        self.record["last"]["QQQ"].update(bid=101,ask=101.01)
        self.record["last"]["DBC"]["time"] = (self.at-timedelta(seconds=8)).isoformat()
        a,b = evaluate(self.record,self.at,self.now)
        self.assertTrue(0<a["Low (pp)"]<1<a["High (pp)"])
        self.assertNotIn("High (pp)",b)

    def test_reject_backfill_and_early_capture(self):
        for t in (OPEN,self.now-timedelta(seconds=1)):
            self.record["checked"] = t.isoformat()
            with self.assertRaises(ValueError):
                evaluate(self.record,self.at,OPEN)
