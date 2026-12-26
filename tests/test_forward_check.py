from unittest import TestCase
from unittest.mock import Mock

from finance_ai.dollar_forward import FUNDS, score
from finance_ai.forward_check import check


class CheckTests(TestCase):
    def setUp(self):
        self.calendar = [dict(date='2025-01-0'+d,open='09:30',close='16:00') for d in '23']
        self.data = {s:[dict(t=row['date']+'T05:00:00Z',o=100,c=close)
                        for row in self.calendar] for s,close in [('SPY',110),('DBC',98)]}
        self.market = Mock(feed='sip')
        self.market.daily_bars_batch.side_effect = lambda funds,start,end: {
            s:rows[:1] if end.startswith('2025-01-02') else rows for s,rows in self.data.items()}
        self.market.daily_bars.side_effect = lambda s,*args:self.data[s]

    def test_archive_and_single_symbol_mismatch(self):
        self.assertEqual(check(self.calendar,self.market,FUNDS,score)['sessions'],2)
        self.assertEqual(self.market.daily_bars_batch.call_count,2)
        self.market.daily_bars.side_effect = lambda s,*args:self.data['DBC']
        with self.assertRaisesRegex(ValueError,'disagree for SPY'):
            check(self.calendar,self.market,FUNDS,score)

    def test_inverted_comparison_rejected(self):
        def inverted(*args):
            result = score(*args)
            result['excess'] *= -1
            return result
        with self.assertRaisesRegex(ValueError,'Unexpected dollar'):
            check(self.calendar,self.market,FUNDS,inverted)
