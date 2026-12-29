import unittest
from analysis.named_sensitivity import compare, merge, c


class Sensitivity(unittest.TestCase):
    def test_all_four(self):
        out = compare(dict(primary=.25,alternate=.5,tech=.125))
        self.assertTrue(out["positive"])
        self.assertEqual(out["gaps"],{"GOOGL vs SPY":.25,"GOOG vs SPY":.5,
                                     "GOOGL vs QQQ":.125,"GOOG vs QQQ":.375})

    def test_tie_or_negative(self):
        for a,b,q in [(.1,.2,.1),(.2,.1,.15),(-.1,.1,-.2)]:
            self.assertFalse(compare(dict(primary=a,alternate=b,tech=q))["positive"])

    def test_unpaired(self):
        for field in ("primary","alternate","tech"):
            row = dict(primary=1,alternate=2,tech=3)
            row[field] = None
            self.assertEqual(compare(row),dict(status="unpaired"))

    def test_same_quote(self):
        row = dict(SPY={"t":"a"},AAPL=1,GOOGL=2)
        self.assertIsNone(merge(row,dict(SPY={"t":"b"})))
        self.assertIsNone(merge({},{}))
        self.assertEqual(merge(row,dict(SPY={"t":"a"},GOOG=3,QQQ=4,AAPL=5)),
                         dict(row,GOOG=3,QQQ=4))

    def test_baseline_matches_decision(self):
        rows = [dict(primary=1,gross=1,alternate=b,tech=q) for b,q in
                [(2,.5),(1,1),(2,None),(0,-1)]]
        result = c.summarize(rows)
        self.assertEqual(result["full_count"],3)
        self.assertEqual(result["full_wins"],sum(compare(r).get("positive",False) for r in rows))
