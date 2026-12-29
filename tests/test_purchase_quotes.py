from unittest import TestCase
from datetime import timedelta
from analysis.purchase_quotes import evaluate, parse_timestamp, bar_comparison


class PurchaseQuotes(TestCase):
    def setUp(self):
        self.a = parse_timestamp("2026-12-17T14:37:00Z")
        self.b = self.a+timedelta(hours=5)
        def point(t):
            return {s:dict(time=(t-timedelta(seconds=1)).isoformat(),bid=100,ask=100.1)
                    for s in ("ABC","SPY")}
        self.first,self.last = point(self.a),point(self.b)

    def test_rejected_weight_stays_cash(self):
        self.first["XYZ"] = dict(self.first["ABC"],ask=101)
        r = evaluate(["ABC","XYZ"],self.a,self.b,self.first,self.last)
        self.assertEqual(r["rejected"],{"XYZ":"spread"})
        self.assertAlmostEqual(r["gap_pp"],50*(100/100.1*.999/1.001-1))
        self.assertLess(r["gap_pp"],r["mid_pp"])

    def test_missing_exit_cannot_erase_position(self):
        self.last["ABC"] = {"error":"unavailable"}
        r = evaluate(["ABC"],self.a,self.b,self.first,self.last)
        self.assertIsNone(r["gap_pp"])
        self.assertEqual(r["entered"],1)

    def test_cash_still_competes_with_spy(self):
        d = dict(date="2026-12-17",open="09:30")
        minutes = {s:[dict(t=self.a.isoformat(),o=100)] for s in ("ABC","SPY")}
        prices = {s:{d["date"]:dict(c=102)} for s in minutes}
        result = bar_comparison(d,["ABC"],minutes,prices,["ABC"])
        self.assertAlmostEqual(result["filtered_pp"],-2)

    def test_retry_preserves_weights_and_original_benchmark(self):
        from analysis.purchase_retry import compare
        retry = self.a + timedelta(minutes=23)
        self.first["XYZ"] = {"error":"unavailable"}
        self.last["XYZ"] = dict(self.last["ABC"], bid=102, ask=102.1)
        second = {s:dict(time=(retry-timedelta(seconds=1)).isoformat(),bid=p,ask=p+.1)
                  for s,p in (("ABC",80),("XYZ",100),("SPY",110))}
        def check():
            return compare(["ABC","XYZ"], self.a, retry, self.b, self.first, second, self.last)
        row = check()
        self.assertEqual(row["added"],1)
        self.assertAlmostEqual(row["retry_pp"],50*((100+102)/100.1*.999/1.001-2))
        self.last["XYZ"] = {"error":"unavailable"}
        self.assertIsNone(check()["retry_pp"])
        second["XYZ"] = {"error":"unavailable"}
        self.assertEqual(check()["retry_pp"],row["base_pp"])
