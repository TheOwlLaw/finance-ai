from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.headline_quotes import replay, MissingQuote, parse_timestamp


class HeadlineQuoteTests(TestCase):
    opening = parse_timestamp('2026-12-17T14:30:00Z')

    @patch('finance_ai.headline_quotes.boundary')
    def test_recheck_required(self, boundary):
        boundary.side_effect = [{},MissingQuote('wide'),{}]
        row = replay(Mock(feed='sip'),'V',self.opening,{})
        self.assertEqual(row['failures'],{'Recheck':'wide'})
        self.assertIsNone(row['gap'])

    @patch('finance_ai.headline_quotes.boundary')
    def test_prices(self, boundary):
        boundary.side_effect = [{}, {'V':dict(ask=100),'SPY':dict(ask=200)},
                                {'V':dict(bid=102),'SPY':dict(bid=202)}]
        row = replay(Mock(feed='sip'),'V',self.opening,{})
        self.assertAlmostEqual(row['gap'],1)
        self.assertEqual([(c.args[1]-self.opening).total_seconds()
                          for c in boundary.call_args_list],[300,305,3600])
