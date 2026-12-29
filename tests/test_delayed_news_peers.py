from datetime import timedelta
from unittest import TestCase
from analysis.delayed_news_peers import compare, PEERS, news


class PeerStudy(TestCase):
    def setUp(self):
        self.t = news.parse_timestamp("2026-12-29T14:34Z")
        def q(i,p):
            return dict(t=(self.t+i*news.MIN-timedelta(seconds=1)).isoformat(),
                        bp=p,ap=p,bs=1,**{"as":1})
        self.raw = dict(first={s:q(50,100) for s in ("NVDA","SPY",*PEERS)},
                        last={s:q(80,101) for s in ("NVDA","SPY",*PEERS)})
        self.raw["last"]["SPY"] = q(80,99)
        self.raw["last"]["NVDA"] = q(80,100)
        self.raw["last"]["MU"] = q(80,102)

    def test_sector_and_benchmark_can_diverge(self):
        r = compare(self.raw,self.t,-.35)
        self.assertAlmostEqual(r["peer_vs_spy"],2.2)
        self.assertAlmostEqual(r["gap"],-1.2)
        self.assertAlmostEqual(r["after_costs"],-1.2*.999/1.001)
        self.assertTrue(r["correct"])

    def test_no_substitution_for_missing_peers(self):
        del self.raw["last"]["MU"]
        self.assertEqual(compare(self.raw,self.t,-.35),dict(status="unpaired",missing=["MU"]))
