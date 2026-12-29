from unittest import TestCase
from analysis.insider_jump import evaluate, screen


class JumpTest(TestCase):
    def test_no_filing_day_data(self):
        days = list(range(25))
        bars = {d:dict(o=100,c=100) for d in days}
        bars[21]["c"] = 140
        self.assertEqual(screen(bars,days,21),"quiet")
        bars[20]["c"] = 90
        self.assertEqual(screen(bars,days,21),"jump")
        del bars[0]
        self.assertEqual(screen(bars,days,21),"unknown")

    def test_keep_skipped_weight_in_spy(self):
        flat = {d:dict(o=100,c=100) for d in range(25)}
        a = dict(flat, **{})
        a[20] = dict(o=100,c=120)
        a[24] = dict(o=100,c=80)
        b = flat.copy()
        b[24] = dict(o=100,c=110)
        rows = [dict(filing_date=21,entry_session=22,symbol=s) for s in ("A","B","B")]
        counts, missing, daily, weight = evaluate(rows,dict(SPY=flat,A=a,B=b),3,0)
        self.assertEqual(weight,.5)
        self.assertEqual(counts,dict(jump=1,quiet=1))
        self.assertFalse(missing)
        for value, expected in zip(daily[0],(-5,5,-2.5)):
            self.assertAlmostEqual(value,expected)
