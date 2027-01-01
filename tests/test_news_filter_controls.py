from unittest import TestCase
from analysis.news_filter_controls import study


class FilterControls(TestCase):
    def test_missing_and_unpriced_are_not_cash_returns(self):
        def call(day,s,x,net):
            return {"Ticker":s,"Session":day,"Start UTC":"14:34","Status":"Measured",
                    "Signal (pp)":x,"Pick":s,"Stock net vs SPY (pp)":net,"Pick net vs SPY (pp)":net}
        records = [call("a","A",.3,2),call("a","B",.1,-1),call("b","C",.2,3),
                   dict(call("c","A",.3,1),Status="Unpaired"),dict(Status="Missing")]
        out = study(records)
        self.assertEqual(out["days"],2)
        self.assertEqual(out["unavailable_strong"],1)
        self.assertEqual(out["original"],1.75)
        self.assertEqual(out["filtered"]["score"],.5)
        self.assertEqual(out["omit_day"],(0,1))
        self.assertIsNone(study([])["filtered"])
