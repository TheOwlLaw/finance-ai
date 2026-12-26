from unittest import TestCase
from analysis.purchase_delay import baskets, measure


class DelayedReports(TestCase):
    def test_timing_and_repeat_filter(self):
        calendar = [dict(date="2026-12-"+d,open="09:30") for d in ("17","18","24")]
        def row(s,day,t):
            date = "2026-12-"+day
            return dict(symbol=s,observed=date+"T"+t+"Z",published=date+"T07:00:00Z",url=s)
        rows = [row("A","17","14:15:00"),row("A","18","14:15:00"),
                row("B","17","14:15:01"),row("C","17","13:00:00"),row("A","24","14:15:00")]
        self.assertEqual(baskets(rows[::-1],calendar),
                         {"2026-12-17":["A"],"2026-12-18":["B"],"2026-12-24":["A"]})

    def test_equal_session_weight_and_missing_prices(self):
        groups = {"1":["A","B"],"2":["B"]}
        flat = dict(o=100,c=100)
        prices = {"SPY":{"1":flat,"2":flat},"A":{"1":dict(o=100,c=104)},"B":{"1":flat,"2":flat}}
        result = measure(groups,prices)
        self.assertAlmostEqual(result["mean_pp"],101*.999/1.001-100)
        self.assertAlmostEqual(result["without_best_pp"],100*.999/1.001-100)
        del prices["A"]["1"]
        with self.assertRaises(KeyError):
            measure(groups,prices)

    def test_earlier_receipt_keeps_original_batch_weights(self):
        from analysis.purchase_delay import paired
        actual = {"2":["A","B"],"3":["C"]}
        early = {"1":["A"],"2":["B","C"]}
        prices = {s:{d:dict(o=100,c=100) for d in "123"} for s in ("SPY","A","B","C")}
        prices["A"]["1"]["c"] = 104
        prices["C"]["2"]["c"] = 99
        result = paired(actual,early,prices)
        self.assertEqual(result["moved"],2)
        self.assertAlmostEqual(result["mean_delta_pp"],.5*.999/1.001)
        self.assertAlmostEqual(result["omit_one_delta_pp"]["3"],2*.999/1.001)
        for invalid in ({"1":["A"]},{"3":["A","B","C"]},{"1":["A","A","B","C"]}):
            with self.assertRaises(ValueError):
                paired(actual,invalid,prices)

    def test_publication_timing_requires_calendar_and_buffer(self):
        calendar = [dict(date="2026-12-"+d,open="09:30") for d in ("17","18")]
        row = dict(symbol="A",observed="2026-12-17T23:00:00Z",published="2026-12-17T13:15:00Z",url="a")
        self.assertEqual(baskets([row],calendar,latency=60),{"2026-12-17":["A"]})
        self.assertEqual(baskets([row],calendar,latency=61),{"2026-12-18":["A"]})
        with self.assertRaises(ValueError):
            baskets([row],calendar[1:],latency=60)

    def test_speaker_weights_and_first_receipt(self):
        from analysis.purchase_delay import speaker_balance
        day = "2026-12-17"
        rows = [dict(symbol=s, speaker=name, observed=day+"T14:00Z", published=day+"T06:00Z",
                     url=str(i)) for i,(s,name) in enumerate([("A","x"),("B","x"),("C","y"),("A","y")])]
        groups = baskets(rows[::-1], [dict(date=day,open="09:30")], attribution=True)
        prices = {s:{day:dict(o=100,c=110 if s=="C" else 100)} for s in ("A","B","C","SPY")}
        result = speaker_balance(groups, prices)
        self.assertEqual(result["counts"][day], [1,2])
        self.assertAlmostEqual(result["mean_pp"], 105*.999/1.001-100)
        self.assertEqual(result["omit_day_pp"], {})
