from datetime import timedelta
from unittest import TestCase
from analysis.disclosed_costs import components,q


class BasketCosts(TestCase):
    def test_rejected_weights_and_fees_on_crossed_prices(self):
        def row(t,p,spread=0):
            return dict(t=(t-timedelta(seconds=1)).isoformat(),bp=p-spread,ap=p+spread,
                        bs=1,**{"as":1})
        name = q.NAMES[0]
        raw = dict(first={"SPY":row(q.ENTRY,100),name:row(q.ENTRY,100,.02)},
                   last={"SPY":row(q.END,101),name:row(q.END,103,.03)})
        r = components(raw,q.ENTRY,q.END)
        self.assertAlmostEqual(r["stocks"],2/12)
        self.assertAlmostEqual(r["cash"],-11/12)
        ratio = 102.97/100.02
        self.assertAlmostEqual(r["spread"],100*(ratio-1.03)/12)
        self.assertAlmostEqual(r["fees"],100*ratio*(.999/1.001-1)/12)
        del raw["last"][name]
        self.assertIsNone(components(raw,q.ENTRY,q.END))
        del raw["first"][name]
        self.assertIsNone(components(raw,q.ENTRY,q.END))
