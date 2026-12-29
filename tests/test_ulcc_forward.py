from datetime import timedelta
from unittest import TestCase
from analysis.ulcc_forward import evaluate, parse_timestamp


class FrontierTest(TestCase):
    def setUp(self):
        self.a = parse_timestamp("2026-12-29T16:00Z")
        self.b = parse_timestamp("2026-12-29T20:50Z")
        def point(t,p):
            return dict(t=(t-timedelta(seconds=1)).isoformat(),bp=p,ap=p,bs=1,**{"as":1})
        self.raw = dict(entry={s:point(self.a,100) for s in ("ULCC","SPY","JETS")},
                        exit=dict(ULCC=point(self.b,101),SPY=point(self.b,100),JETS=point(self.b,102)))

    def test_market_and_industry_gap(self):
        result = evaluate(self.raw,self.a,self.b)
        self.assertAlmostEqual(result["gap"],1)
        self.assertAlmostEqual(result["sector"],-1)
        self.assertAlmostEqual(result["net"],101*.999/1.001-100)

    def test_industry_is_optional(self):
        del self.raw["entry"]["JETS"]
        result = evaluate(self.raw,self.a,self.b)
        self.assertIsNone(result["sector"])
        self.assertAlmostEqual(result["gap"],1)

    def test_no_score_for_wide_stock_or_missing_benchmark(self):
        self.raw["entry"]["ULCC"]["ap"] = 101
        self.assertEqual(evaluate(self.raw,self.a,self.b)["status"],"unscored")
        self.raw["entry"]["ULCC"]["ap"] = 100
        del self.raw["exit"]["SPY"]
        self.assertEqual(evaluate(self.raw,self.a,self.b)["status"],"unscored")
