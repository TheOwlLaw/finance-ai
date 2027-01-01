from datetime import date, timedelta
import unittest

from finance_ai.earnings_reaction import select_events
from finance_ai.guidance_backtest import event_outcome


class EarningsReactionTests(unittest.TestCase):
    def test_friday_disclosure_observes_monday_close_before_tuesday_entry(self):
        start = date(2026, 1, 8)
        sessions = [(start + timedelta(days=i)).isoformat() for i in range(13)
                    if (start + timedelta(days=i)).weekday() < 5]
        plan = {'symbols': ['ABC'], 'benchmark': 'SPY', 'holding_sessions': 5,
                'filing_dates': ['2026-01-01', '2026-12-31'], 'initial_relative_return_minimum': .02}
        event = {'symbol': 'ABC', 'filed_on': '2026-01-09', 'form': '8-K', 'items': ['2.02'],
                 'accession': 'a', 'content_hash': 'hash'}
        prices = {symbol: {day: {'o': 100, 'c': 100} for day in sessions} for symbol in ['SPY', 'ABC']}
        prices['ABC']['2026-01-12']['c'] = 103
        signals, counts = select_events([event, {**event, 'accession': 'b'}], prices, sessions, plan)
        self.assertEqual(counts['duplicate_issuer_day'], 1)
        signal = signals[0]
        self.assertEqual((signal['reaction_end'], signal['entry_session'], signal['primary_exit_session']),
                         ('2026-01-12', '2026-01-13', '2026-01-19'))
        outcome = event_outcome(signal, prices['ABC'], prices['SPY'], 10)
        self.assertLess(outcome['excess_return'], 0)
