from unittest import TestCase
from analysis.dbc_daytime import compare, marks, stamp, MIN


class Daytime(TestCase):
    def test_short_day_and_missing_prints(self):
        day = dict(date="2026-12-24",open="09:30",close="13:00")
        def bar(side,delta,price):
            return dict(t=(stamp(day,side)+delta*MIN).isoformat(),o=price)
        rows = [bar("open",4,50),bar("open",7,100),bar("close",-10,101)]
        self.assertEqual(marks(rows,[day]),[((100,2),(101,0))])
        with self.assertRaises(ValueError):
            marks(rows+[rows[1]],[day])
        with self.assertRaises(ValueError):
            marks([bar("open",10,99),rows[-1]],[day])

    def test_passive_leg_keeps_overnight_and_pays_only_twice(self):
        prices = [((100,0),(100,0)),((110,0),(110,0))]
        result = compare(prices,prices,10)
        f = .999/1.001
        self.assertAlmostEqual(result["gap"],100*(f*f-1.1*f))
        self.assertAlmostEqual(result["vs_dbc"],result["gap"])
        self.assertAlmostEqual(compare(prices,prices,0)["gap"],-10)
        with self.assertRaises(ValueError):
            compare(prices,[],0)
