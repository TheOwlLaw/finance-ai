from unittest import TestCase
from analysis.dbc_midday_controls import assess, shuffle, controls


class MiddayControls(TestCase):
    def test_same_month_and_equal_exposure(self):
        def item(date,pick,value):
            return dict(date=date,pick=pick,dbc_net=value,status="measured")
        a = item("2026-09-01","DBC",2)
        b = item("2026-09-02","Abstain",-1)
        c = item("2026-08-03","Abstain",99)
        d = dict(a,date="2026-09-03",status="unpriced")
        row, = assess([a,b,c,d])
        self.assertEqual(row["random"],.5)
        self.assertEqual(row["edge"],1.5)
        self.assertEqual(shuffle([a,b],100),shuffle([a,b,c,d],100))
        self.assertIsNone(shuffle([a,c]))
        with self.assertRaises(ValueError):
            assess([a,a])

    def test_missing_signal_is_not_control(self):
        calls = [(dict(date="2026-08-02"),"Missing",None,1)]
        self.assertEqual(list(controls(calls)),[])
