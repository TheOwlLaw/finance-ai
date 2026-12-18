from unittest import TestCase
from finance_ai.commodity_weakness import PROXIES, substitute, windows


class CommodityTests(TestCase):
    strategy = dict(kind='momentum',lookback=126,symbols=['DBC','SPY'])

    def test_requires_every_proxy_and_dbc_lead(self):
        history = {s:[101]+[100]*21 for s in PROXIES}
        history.update(DBC=[100]*126+[120],SPY=[100]*127)
        self.assertEqual(substitute(history,self.strategy),'SPY')
        for symbol in PROXIES:
            history[symbol][-1]=101
            self.assertEqual(substitute(history,self.strategy),'DBC')
            history[symbol][-1]=100
        history['DBC'][-1]=90
        self.assertIsNone(substitute(history,self.strategy))

    def test_entry_after_signal_and_no_overlap(self):
        days = [f'2020-{i:03d}' for i in range(169)]
        bars = {s:{d:dict(o=100,c=300-i if s in PROXIES else 100+i if s=='DBC' else 100)
                   for i,d in enumerate(days)} for s in ['DBC','SPY',*PROXIES]}
        bars['DBC'][days[127]]['o']=200
        hits,rows = windows(days,bars,self.strategy)
        self.assertEqual(len(hits),22)
        self.assertEqual([r['entry'] for r in rows],[days[127],days[148]])
        self.assertAlmostEqual(rows[0]['dbc'],247*.999/(200*1.001)-1)
        self.assertEqual(rows[-1]['exit'],days[-1])
