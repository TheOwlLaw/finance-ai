from unittest import TestCase
from analysis.relative_disagreement import targets, gaps_for


class DisagreementTests(TestCase):
    def test_only_both_below_half(self):
        self.assertEqual(targets("DBC",(.49,.49),.51),("DBC","SPY","DBC"))
        self.assertEqual(targets("DBC",(.5,.49),.48),("DBC","DBC","SPY"))
        self.assertEqual(targets(None,(),0),(None,)*3)

    def test_nonoverlap_and_exact_horizon(self):
        days = list(range(44))
        choices = {d:("DBC","SPY","DBC") for d in days}
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("DBC","SPY")}
        bars["DBC"][20]["c"] = 101
        choices[21] = ("DBC",)*3
        gaps = gaps_for(days,choices,bars,0,"DBC")
        self.assertEqual(len(gaps),1)
        self.assertAlmostEqual(gaps[0],9990/10010)
        self.assertEqual(gaps_for(days,choices,bars,1,"DBC"),[0,0])
