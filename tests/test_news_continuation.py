from unittest import TestCase
from analysis.news_continuation import eligible, score, MIN, parse_timestamp


class ContinuationTests(TestCase):
    def test_early_close_and_duplicates(self):
        cal = {"2026-12-24":dict(date="2026-12-24",open="09:30",close="13:00")}
        def row(t,s):
            stamp = "2026-12-24T"+t+"Z"
            return stamp,stamp,s
        rows = [row("14:29","X"),row("15:02","X"),row("15:01","X"),row("17:23","Y")]
        self.assertEqual(list(eligible(rows,cal)),[
            ("2026-12-24","X",parse_timestamp("2026-12-24T15:02Z"))])

    def test_separate_signal_and_result(self):
        start = parse_timestamp("2026-12-24T15:02Z")
        raw = {s:[dict(t=(start+i*MIN).isoformat(),o=100) for i in range(37)] for s in ("X","SPY")}
        raw["X"][5]["o"] = 103
        raw["X"][6]["o"] = 200
        raw["X"][36]["o"] = 204
        raw["SPY"][36]["o"] = 101
        first,after = score(raw,"X",start)
        self.assertAlmostEqual(first,3)
        self.assertAlmostEqual(after,1)
        raw["SPY"].pop(10)
        with self.assertRaises(ValueError):
            score(raw,"X",start)

    def test_drop_entire_sessions_and_weight_dates_equally(self):
        from analysis.news_continuation import sensitivity
        results = {"a":[2,4],"b":[-2],"c":[5]}
        controls = {"a":[1]*10,"b":[0]*5,"c":[1]*5}
        self.assertEqual(sensitivity(results,controls),
                         {"a":(2,1),"b":(-2,3),"c":(4,0)})
        self.assertEqual(sensitivity({"b":[-2]},{"b":[0]*5})["b"],(-2,None))
        with self.assertRaises(ValueError):
            sensitivity(results,{"a":[1]*10})
        controls["a"].pop()
        with self.assertRaises(ValueError):
            sensitivity(results,controls)
