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
        self.assertAlmostEqual(r["spread_only_pp"],.1)
        raw["first"]["XYZ"]["ap"] = 100.12
        crossed = result(raw,"XYZ",self.t,1)
        self.assertGreater(crossed["price_gap_pp"],0)
        self.assertLess(crossed["spread_only_pp"],0)
        self.assertGreater(crossed["spread_only_pp"],crossed["stock_net_pp"])
        self.assertLess(r["rule_pp"],0)
        self.assertEqual(result(raw,"XYZ",self.t,-1)["rule_pp"],0)
        del raw["last"]["XYZ"]
        self.assertEqual(result(raw,"XYZ",self.t,-1)["status"],"unpaired")

    def test_spread_can_reverse_midpoint_direction(self):
        def pair(i,p):
            def q(v):
                return {"bp":v-.04, "ap":v+.04, "bs":1, "as":1,
                        "t":(self.t+i*MIN-timedelta(seconds=1)).isoformat()}
            return dict(SPY=q(100),XYZ=q(p))
        raw = dict(first=pair(50,100),last=pair(80,99.99))
        row = result(raw,"XYZ",self.t,-1)
        self.assertTrue(row["direction_correct"])
        self.assertLess(row["low"],row["price_gap_pp"])
        self.assertGreater(row["high"],0)
        self.assertEqual(row["rule_pp"],0)

    def test_reader_does_not_fetch_or_write(self):
        from analysis.delayed_news import capture
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        with TemporaryDirectory() as tmp, patch("analysis.delayed_news.utc_now",return_value=self.t+96*MIN):
            root = Path(tmp)
            self.assertEqual(capture(None,"XYZ",self.t,-1,root)["status"],"awaiting quotes")
            self.assertEqual(list(root.iterdir()),[])
