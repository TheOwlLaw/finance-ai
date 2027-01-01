from unittest import TestCase
from analysis.trio_comparison import hold
from analysis.trio_selection import returns, walk, rank


class TrioSelectionTests(TestCase):
    def test_all_combinations_match_accounting(self):
        names = list("ABCDEFG")+["SPY"]
        bars = {s:{0:dict(o=100,c=100),1:dict(o=100,c=100+i)} for i,s in enumerate(names)}
        scores, net = returns([0,1],bars,names)
        self.assertEqual(len(scores),56)
        for group,result in scores.items():
            self.assertAlmostEqual(result,100*hold([0,1],bars,group,10)[0])
        self.assertEqual(rank(scores,("F","G","SPY")),1)

    def test_decision_uses_previous_block(self):
        a,b = ("A","B","C"),("A","B","D")
        first = {a:10,b:9}
        second = {a:-10,b:20}
        row, = walk([(first,{"SPY":0}),(second,{"SPY":2})],b)
        self.assertEqual(row["chosen"],a)
        self.assertEqual(row["prior_winner"],-12)
        self.assertEqual(row["fixed"],18)
