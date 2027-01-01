from unittest import TestCase
from analysis.selector_leadership import attribution


class AttributionTests(TestCase):
    def test_leader_is_larger_benchmark_return_and_ties_excluded(self):
        rows = [dict(start=i, end=i+1, SPY=s, QQQ=q)
                for i,(s,q) in enumerate([(1,3),(2,-1),(-2,1),(0,0)])]
        a,b = attribution(rows,2)
        self.assertEqual((a["leader"],a["offset"],a["n"],a["beat_spy"]),("SPY",0,2,50))
        self.assertEqual((a["spy_gap"],a["qqq_gap"]),(-0.5,2))
        self.assertEqual((b["leader"],b["offset"],b["n"],b["beat_spy"]),("QQQ",1,1,100))

    def test_reject_shared_session(self):
        rows = [dict(start=i,end=i+2,SPY=0,QQQ=2) for i in range(3)]
        with self.assertRaises(ValueError):
            list(attribution(rows,2))
