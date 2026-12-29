from unittest import TestCase
from datetime import timedelta
from analysis.disclosed_interim import breakdown, q, END


class DisclosureInterim(TestCase):
    def setUp(self):
        def quote(t,p):
            return dict(bp=p,ap=p,bs=1,**{"as":1},t=(t-timedelta(seconds=1)).isoformat())
        def point(t,spy):
            return dict(SPY=quote(t,spy),A=quote(t,100),ETF=quote(t,100))
        self.raw = dict(first=point(q.ENTRY,100),last=point(END,98))
        self.picks = dict(A="ETF",B="MISSING")

    def test_cash_slot_and_costs(self):
        result = breakdown(self.raw,self.picks)
        active,cash = result["rows"]
        self.assertEqual(cash["Reference"],"Cash")
        self.assertAlmostEqual(cash["Contribution vs SPY (pp)"],1.)
        self.assertEqual(cash["Contribution vs reference (pp)"],0)
        self.assertLess(active["Contribution vs reference (pp)"],0)
        self.assertAlmostEqual(result["gross"],2.)
        self.assertGreater(result["matched"],result["original"])

    def test_missing_active_peer_or_exit_blocks_score(self):
        for name in ("A","ETF"):
            raw = dict(self.raw,last={s:v for s,v in self.raw["last"].items() if s!=name})
            with self.assertRaises(ValueError):
                breakdown(raw,self.picks)
