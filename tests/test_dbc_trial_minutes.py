from unittest import TestCase
from analysis.dbc_trial_minutes import ratios, required, reprice


class TrialMinutes(TestCase):
    def test_turnover_and_cash(self):
        rows = [dict(entry="a", picks=["DBC", "DBC", None])]
        base = required(list("abcdef"), rows, 2, both=False)
        self.assertEqual(base, {"a":{"SPY","DBC"}, "e":{"DBC"}})
        self.assertEqual(required(list("abcdef"), rows, 2), dict(base, c={"SPY","DBC"}))
        rows[0]["picks"] = ["DBC","QQQ","QQQ"]
        self.assertEqual(required(list("abcdef"),rows,2)["c"], {"SPY","DBC","QQQ"})

    def test_relative_adjustment_and_missing_minutes(self):
        day = "2026-07-16"
        minute = dict(t=day+"T13:35:00Z",o=102)
        data = dict(minutes={"DBC":[minute]},daily={"DBC":[dict(t=day+"T04:00:00Z",o=100)]})
        changes = {day:ratios(day,data,range(5,15))}
        bars = {"DBC":{day:dict(o=50,c=53)}}
        self.assertEqual(reprice(bars,changes,5)["DBC"][day],dict(o=51,c=53))
        self.assertEqual(bars["DBC"][day]["o"],50)
        with self.assertRaises(KeyError):
            reprice(bars,changes,6)
        data["minutes"]["DBC"].append(minute)
        with self.assertRaises(ValueError):
            ratios(day,data,range(5,15))
