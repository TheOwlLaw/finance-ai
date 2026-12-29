from unittest import TestCase
from analysis.dbc_day_two import evaluate


class DayTwo(TestCase):
    def test_switch_keeps_first_overnight_and_pays_four_fills(self):
        def day(a,b):
            return ((a,0),(b,0))
        dbc = [day(100,99)]+[day(90,90)]*20
        spy = [day(100,100)]+[day(110,121)]*20
        f = .999/1.001
        r = evaluate(dbc,spy,10)
        self.assertTrue(r["switch"])
        self.assertAlmostEqual(r["gain"],100*(.9*1.1*f*f-.9*f))
        self.assertAlmostEqual(r["gap"],100*(.9*1.1*f*f-1.21*f))
        self.assertAlmostEqual(r["remaining"],-10*f)
        dbc[-1] = day(90,180)
        self.assertTrue(evaluate(dbc,spy,10)["switch"])

    def test_tie_holds_and_incomplete_period_fails(self):
        p = [((100,0),(100,0))]*21
        self.assertFalse(evaluate(p,p,10)["switch"])
        self.assertEqual(evaluate(p,p,10)["gain"],0)
        with self.assertRaises(ValueError):
            evaluate(p[:-1],p,10)
