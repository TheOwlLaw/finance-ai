from unittest import TestCase
from datetime import date,timedelta
from analysis.qqq_early_horizon import windows,matched,stamp,MIN,FUNDS


class EarlyHorizonTests(TestCase):
    def test_exact_horizon_and_missing_delayed_entry(self):
        days = [dict(date=str(date(2026,1,1)+timedelta(days=i)),open="09:30",close="16:00") for i in range(22)]
        bars = {s:{days[1]["date"]:dict(o=100),days[-1]["date"]:dict(c=102 if s=="QQQ" else 100)} for s in FUNDS}
        t = stamp(days[1],"open")
        mins = {s:{stamp(days[0],"close")-MIN:dict(c=100),t-116*MIN:dict(c=99 if s=="QQQ" else 100)} for s in FUNDS}
        row, = windows(days,bars,mins)
        self.assertAlmostEqual(row["signal"],-1)
        self.assertAlmostEqual(row["opening"],2*.999/1.001)
        self.assertIsNone(row["delayed"])
        for s in FUNDS:
            mins[s][t+5*MIN] = dict(o=102 if s=="QQQ" else 100)
        self.assertAlmostEqual(next(windows(days,bars,mins))["delayed"],0)
        self.assertEqual(list(windows(days[:-1],bars,mins)),[])

    def test_match_excludes_unpaired_months_and_missing(self):
        data = [dict(entry=d,signal=x,gap=y) for d,x,y in (
            ("2026-01-02",-.18,2),("2026-01-05",0,1),("2026-01-06",None,50),
            ("2026-02-02",-.2,-10),("2026-02-03",.1,None))]
        self.assertEqual(matched(data,"gap"),{"2026-01":1})
