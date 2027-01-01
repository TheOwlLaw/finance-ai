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

    def test_pair_difference_reconciles_with_unequal_cash(self):
        from analysis.official_sales_costs import difference
        from analysis.official_sales_pair import score
        def quotes(t,prices):
            return {s:dict(t=(t-timedelta(seconds=1)).isoformat(),bp=p-.01,ap=p+.01,
                           bs=1,**{"as":1}) for s,p in prices.items()}
        raw = dict(first=quotes(q.ENTRY,dict(SPY=100,A=100,B=100)),
                   last=quotes(q.END,dict(SPY=101,A=103,B=99)))
        groups = dict(purchases=["A","C"],sales=["B"])
        gap = score(groups,raw)["purchase_minus_sale_pp"]
        diff = difference(groups,raw,q.ENTRY,q.END,gap)
        self.assertAlmostEqual(diff["cash"],-.5)
        self.assertAlmostEqual(diff["stocks"],3)
        self.assertAlmostEqual(sum(diff.values()),gap)
        with self.assertRaises(ValueError):
            difference(groups,raw,q.ENTRY,q.END,gap+1)
        self.assertIsNone(difference(groups,raw,q.ENTRY,q.END,None))

    def test_invalid_basket(self):
        for names in ([],["A","A"],["SPY"]):
            with self.assertRaises(ValueError):
                components({},q.ENTRY,q.END,names=names)

    def test_traded_benchmark_uses_ask_then_bid_and_both_fees(self):
        from analysis.disclosed_costs import paired_costs
        parts = dict(stocks=.3,cash=-.2,spread=-.04,fees=-.1)
        raw = dict(first={"SPY":dict(ap=101,bp=99)},last={"SPY":dict(ap=104,bp=102)})
        r = paired_costs(parts,raw)
        self.assertAlmostEqual(r["gross"],.1)
        self.assertAlmostEqual(r["drag"],.14)
        self.assertAlmostEqual(r["original"],-.04)
        self.assertAlmostEqual(r["matched"],-.04+100*(1.03-102/101*.999/1.001))
