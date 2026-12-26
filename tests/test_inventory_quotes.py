from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from finance_ai.inventory_quotes import boundary, collect, evaluate, MissingQuote, parse_timestamp


class QuoteTests(TestCase):
    def setUp(self):
        self.entry = parse_timestamp('2026-12-16T15:46:00Z')
        self.now = self.entry+timedelta(minutes=76)
        self.plan = json.loads(Path('config/eia_paired_quotes_v1.json').read_bytes())
        self.call = dict(entry=self.entry.isoformat(),group='above',week='2026-12-11')
        self.market = Mock(feed='sip')
        self.broker = Mock()
        self.broker.calendar.return_value = [dict(date='2026-12-16',open='09:30',close='16:00')]

    def quote(self,age=1,price=100,**overrides):
        q = dict(t=(self.entry-timedelta(seconds=age)).isoformat(),bp=price,ap=price+.01,bs=100)
        q['as'] = 100
        q.update(overrides)
        return dict(quotes=[q])

    def test_rejects_stale_simultaneous_crossed_wide_and_skewed(self):
        for q in [self.quote(16),self.quote(0),self.quote(ap=99),self.quote(ap=101),
                  self.quote(bs=0),self.quote(12),dict(quotes=[])]:
            self.market._get.side_effect = [self.quote(),q]
            with self.assertRaises(MissingQuote):
                boundary(self.market,self.entry,self.plan)

    def test_no_early_fetch_and_separate_archive(self):
        self.assertIsNone(evaluate(self.call,self.broker,self.market,self.now-timedelta(seconds=1),self.plan))
        self.broker.calendar.assert_not_called()
        self.market._get.side_effect = [self.quote(),self.quote(),self.quote(-3599,101),self.quote(-3599)]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/eia_paired_quotes_v1.json').write_text(json.dumps(self.plan))
            args = (root,[self.call],self.broker,self.market,self.now)
            result = collect(*args)
            self.assertEqual(result['measured'],1)
            self.assertAlmostEqual(result['groups']['above']['cross'],1/100.01)
            self.assertEqual(collect(*args),result)
            self.assertEqual(self.market._get.call_count,4)
            self.call['group']='below'
            with self.assertRaises(ValueError):
                collect(*args)
