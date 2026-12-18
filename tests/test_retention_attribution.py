from unittest import TestCase
from finance_ai.retention_attribution import attribute


class AttributionTests(TestCase):
    def test_hold_and_switch(self):
        days = list('abc')
        bars = {s:{d:dict(o=v,c=v) for d,v in zip(days,values)}
                for s,values in [('SPY',[100,100,100]),('QQQ',[100,110,120])]}
        result = attribute(days,bars,dict(a='QQQ',b='QQQ',c='SPY'),1,10)
        self.assertEqual([r['held'] for r in result['intervals']],[False,True])
        self.assertAlmostEqual(result['totals']['QQQ'],20*.999/1.001)
        self.assertLess(result['totals']['switches'],0)

    def test_matched_cash_and_liquidation(self):
        days = list('abc')
        bars = {'SPY':{d:dict(o=v,c=v+1) for d,v in zip(days,[5,6,8])}}
        result = attribute(days,bars,dict.fromkeys(days,'SPY'),2,10)
        self.assertEqual(result['gap'],0)
        self.assertFalse(result['totals'])
