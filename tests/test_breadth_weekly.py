from unittest import TestCase
from math import log
from analysis.breadth_weekly import schedule,decompose


class WeeklyBreadth(TestCase):
    def test_rebalance_every_five_using_completed_signals(self):
        rows = [dict(target=s) for s in ["RSP"]*3+["QQQ"]*7]
        self.assertEqual([r["target"] for r in schedule(rows,0,True)],["RSP"]*5+["QQQ"])
        self.assertEqual([r["target"] for r in schedule(rows,0,False)],["QQQ"]*6)
        self.assertEqual(rows[4]["target"],"QQQ")
        with self.assertRaises(ValueError):
            list(schedule(rows,5,True))

    def test_old_fund_retained_until_next_entry(self):
        def prices(r,q):
            return {s:dict(bid=p,ask=p) for s,p in zip(("RSP","QQQ","SPY"),(r,q,100))}
        rows = [dict(target="RSP",entry=prices(100,100),exit=prices(100,100)),
                dict(target="QQQ",entry=prices(110,50),exit=prices(90,55))]
        active = dict(fills=4,return_pct=21)
        spy = dict(fills=2,return_pct=0)
        parts = decompose(rows,0,active,spy)
        self.assertAlmostEqual(parts["between"],100*log(1.1))
        self.assertAlmostEqual(parts["afternoon"],100*log(1.1))
        with self.assertRaises(ValueError):
            decompose(rows,10,active,spy)
