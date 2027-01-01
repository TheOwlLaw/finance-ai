from unittest import TestCase
from analysis.news_selection import attribution


def row(s,net,pick=True,day="a",start="10:00"):
    return {"Session":day,"Ticker":s,"Start UTC":start,"Status":"Measured",
            "Pick":s if pick else "SPY","Stock net vs SPY (pp)":net,
            "Pick net vs SPY (pp)":net if pick else 0}


class SelectionTests(TestCase):
    def test_one_pick_per_group_does_not_identify_selection(self):
        result = attribution([row("A",1),row("B",2,False,start="11:00")])
        self.assertIsNone(result["selection"])
        self.assertEqual(result["actual"],result["baseline"])
        self.assertIsNone(attribution([{"Status":"Pending"}]))

    def test_equal_day_weight_preserves_original_score(self):
        from analysis.news_forward import summary
        rows = [row("A",2),row("B",-2,False),row("C",1,start="11:00"),
                row("A",-1,day="b"),{"Status":"Unpaired"}]
        result = attribution(rows)
        self.assertEqual(result["actual"],summary(rows))
        self.assertAlmostEqual(result["selection"],1/3)
        self.assertEqual(result["mixed"],1)
        self.assertEqual(result["positive"],1)

    def test_no_credit_for_always_choosing_spy(self):
        result = attribution([row("A",-5,False),row("B",-2,False)])
        self.assertEqual(result["baseline"],0)
        self.assertIsNone(result["selection"])

    def test_repeated_ticker_or_inconsistent_return(self):
        with self.assertRaises(ValueError):
            attribution([row("A",1)]*2)
        r = row("A",1,False)
        r["Pick net vs SPY (pp)"] = 1
        with self.assertRaises(ValueError):
            attribution([r])


class StrongerLeadsTests(TestCase):
    def test_paired_daily_comparison_at_fee_boundary(self):
        from analysis.news_selection import stronger_leads
        calls = [row("A",2),row("B",-1),row("C",4,False),row("D",1,day="b")]
        for r,x in zip(calls,[.2001,.2,-.1,.01]):
            r["Signal (pp)"] = x
        result = stronger_leads(calls+[{"Status":"Unpaired"}])
        self.assertEqual(result["kept"],1)
        self.assertEqual(result["mixed"],1)
        self.assertAlmostEqual(result["score"],1/3)
        self.assertAlmostEqual(result["delta"],-1/3)
        self.assertAlmostEqual(result["selection"],.25)

    def test_no_inference_when_no_mixed_days(self):
        from analysis.news_selection import stronger_leads
        r = row("A",1,False)
        r["Signal (pp)"] = 0
        self.assertIsNone(stronger_leads([r])["selection"])
        self.assertIsNone(stronger_leads([]))
        for x in (float("nan"),.5):
            r["Signal (pp)"] = x
            with self.assertRaises(ValueError):
                stronger_leads([r])
