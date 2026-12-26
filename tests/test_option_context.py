from datetime import datetime, date, timedelta
from unittest import TestCase
from finance_ai.option_context import NY, expiry, skew


class SkewTests(TestCase):
    def test_pair_quality(self):
        close = datetime(2026,12,15,16,tzinfo=NY)
        exp = expiry(close.date())
        self.assertEqual(exp,date(2027,1,15))
        def pair(delta=.25,lag=0,bid=.98):
            def row(d,t,b):
                return dict(latestQuote=dict(bp=b,ap=1,t=t.isoformat()),greeks=dict(delta=d),
                            impliedVolatility=.25 if d<0 else .2)
            return skew('SPY',exp,close,close+timedelta(hours=1),{
                'SPY270115P00660000':row(-.25,close,.98),
                'SPY270115C00700000':row(delta,close+timedelta(seconds=lag),bid)})
        self.assertAlmostEqual(pair()['skew_points'],5)
        for invalid in [pair(delta=.29),pair(delta=-.25),pair(lag=61),pair(bid=.5),pair(lag=-301),pair(bid=0)]:
            self.assertEqual(invalid['status'],'insufficient_quotes')
