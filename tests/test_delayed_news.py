from datetime import timedelta
from unittest import TestCase
from analysis.delayed_news import result, signal, MIN, parse_timestamp


class DelayedNewsTests(TestCase):
    t = parse_timestamp("2026-12-29T14:34Z")

    def test_time_alignment(self):
        bars = [{"t":(self.t+i*MIN).isoformat(),"o":100} for i in range(6)]
        raw = dict(SPY=bars, XYZ=bars[:-1]+[dict(bars[-1],o=101)])
        self.assertAlmostEqual(signal(raw,"XYZ",self.t),1)
        with self.assertRaises(ValueError):
            signal(raw,"XYZ",self.t+MIN)

    def test_costs_do_not_define_prediction_accuracy(self):
        def pair(i,p):
            def q(v):
                return {"bp":v, "ap":v, "bs":1, "as":1,
                        "t":(self.t+i*MIN-timedelta(seconds=1)).isoformat()}
            return dict(SPY=q(100),XYZ=q(v=p))
        raw = dict(first=pair(50,100),last=pair(80,100.1))
        r = result(raw,"XYZ",self.t,1)
        self.assertTrue(r["direction_correct"])
        self.assertLess(r["rule_pp"],0)
        self.assertEqual(result(raw,"XYZ",self.t,-1)["rule_pp"],0)
        del raw["last"]["XYZ"]
        self.assertEqual(result(raw,"XYZ",self.t,-1)["status"],"unpaired")
