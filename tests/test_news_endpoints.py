from unittest import TestCase
from analysis.news_endpoints import signal,n


class EndpointTests(TestCase):
    def setUp(self):
        self.t = n.parse_timestamp("2026-12-29T16:04Z")
        self.bars = {s:[dict(t=(self.t+i*n.MIN).isoformat(),o=100) for i in range(6)]
                     for s in ("LMT","SPY")}
        self.bars["LMT"][-1]["o"] = 101

    def test_complete_matches_primary(self):
        self.assertAlmostEqual(signal(self.bars,"LMT",self.t),n.signal(self.bars,"LMT",self.t))

    def test_only_alternative_permits_interior_gap(self):
        del self.bars["LMT"][2]
        self.assertAlmostEqual(signal(self.bars,"LMT",self.t),1)
        with self.assertRaises(ValueError):
            n.signal(self.bars,"LMT",self.t)

    def test_missing_endpoint_or_duplicate(self):
        for s,i in [("SPY",0),("LMT",-1)]:
            with self.assertRaises(ValueError):
                signal(dict(self.bars,**{s:self.bars[s][1:] if i==0 else self.bars[s][:-1]}),"LMT",self.t)
        self.bars["LMT"].insert(2,self.bars["LMT"][1])
        with self.assertRaises(ValueError):
            signal(self.bars,"LMT",self.t)
