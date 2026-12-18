from unittest import TestCase
from finance_ai.open_distributions import estimate, PLAN


class AccrualTests(TestCase):
    def setUp(self):
        self.quotes = {s:dict(ask=100,bid=100) for s in PLAN['symbols']}

    def results(self, *actions):
        rows = estimate(self.quotes,self.quotes,'2026-12-23',actions)
        return {r['Fund']:r for r in rows}

    def test_ex_dates_and_entry_cost(self):
        def cash(day):
            return 'cash_dividends',dict(symbol='SPY',id=day,ex_date=day,special=False,rate=1)
        rows = self.results(cash('2026-12-18'),cash('2026-12-23'),cash('2026-12-24'))
        self.assertAlmostEqual(rows['SPY']['Gross distributions (pp)'],1/1.001,places=4)
        self.assertAlmostEqual(rows['50/50']['Gross distributions (pp)'],.5/1.001,places=4)
        self.assertEqual(rows['IEF']['Gross distributions (pp)'],0)
        self.assertEqual(rows['SPY']['Price %'],self.results()['SPY']['Price %'])

    def test_ambiguous_events(self):
        action = dict(symbol='SPY',id='1',ex_date='2026-12-22',special=False,rate=1)
        cash = ('cash_dividends',action)
        for events in [[cash,cash],[('splits',action)],[('cash_dividends',dict(action,special=True))]]:
            with self.assertRaises(ValueError):
                self.results(*events)
