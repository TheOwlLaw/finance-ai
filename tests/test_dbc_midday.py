from unittest import TestCase
from analysis.dbc_midday import decision, matched, stats, OPEN, MIN, FUNDS


class MiddayTests(TestCase):
    def test_unstable_year_and_disagreement(self):
        a = stats([("2021",-.1,1),("2022",-.2,-2),("2023",1,20)],-1)
        self.assertEqual(a["count"],2)
        b = dict(omit=[-3,-1])
        c = dict(omit=[1,2])
        self.assertEqual(decision([a,b]),"Abstain")
        self.assertEqual(decision([c,b]),"Abstain")
        self.assertEqual(decision([b,b]),"SPY")
        self.assertEqual(decision([c,c]),"DBC")

    def test_requires_three_matching_offsets(self):
        bars = {s:{OPEN+i*MIN:{"o":100} for i in (0,1,2,200,201,202)} for s in FUNDS}
        bars["DBC"][OPEN+200*MIN]["o"] = 103
        self.assertAlmostEqual(matched(bars,OPEN,200),1)
        del bars["SPY"][OPEN]
        self.assertIsNone(matched(bars,OPEN,200))
