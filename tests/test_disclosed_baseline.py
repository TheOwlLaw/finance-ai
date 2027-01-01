from datetime import timedelta
from unittest import TestCase
from analysis.disclosed_baseline import score, summarize, stamp, q


class PriorQuotes(TestCase):
    def test_early_close_and_missing_exit(self):
        day = dict(date="2026-11-27",open="09:30",close="13:00")
        def point(t):
            quote = dict(t=(t-timedelta(seconds=1)).isoformat(),bp=100,ap=100,bs=1,**{"as":1})
            return {"SPY":quote,q.NAMES[0]:quote}
        raw = dict(first=point(stamp(day,"open")+timedelta(minutes=7)),
                   last=point(stamp(day,"close")-timedelta(seconds=5)))
        result = score(day,raw)
        self.assertEqual(result["entered"],1)
        self.assertAlmostEqual(result["gap"],100*(.999/1.001-1)/12)
        raw["last"]["SPY"] = dict(raw["last"]["SPY"],bp=101,ap=101)
        rising = score(day,raw)
        self.assertAlmostEqual(rising["cash_pp"],-11/12)
        self.assertAlmostEqual(rising["active_pp"],100*(.999/1.001-1.01))
        del raw["last"][q.NAMES[0]]
        self.assertIsNone(score(day,raw)["gap"])
        del raw["first"][q.NAMES[0]]
        self.assertIsNone(score(day,raw)["gap"])

    def test_missing_measurements_are_not_ties(self):
        rows = [dict(date=str(i),gap=g,entered=1) for i,g in enumerate([None,0.,2.])]
        self.assertEqual(summarize(rows),dict(total=3,measured=2,wins=1,
                         mean_pp=1.,median_pp=1.,entries=3))
        with self.assertRaises(ValueError):
            summarize(rows+rows)
