from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from finance_ai.ownership_quotes import review, snapshot, compare


class QuoteTests(TestCase):
    def test_spread_exclusion_preserves_diagnostic(self):
        market = Mock(feed='sip')
        when = datetime(2026,12,18,14,35,tzinfo=timezone.utc)
        market._get.side_effect = [
            dict(quotes=[dict(bp=100,ap=a,bs=1,**{'as':1},t='2026-12-18T14:34:59Z')])
            for a in (103,100.01)]
        entry = snapshot(market,when)
        self.assertFalse(entry['passed'])
        self.assertAlmostEqual(entry['spreads']['AD'],30000/101.5)
        self.assertAlmostEqual(compare(entry,entry)['returns']['AD'],100/103-1)
        self.assertFalse(compare(entry,entry)['passed'])
        self.assertNotIn('returns',compare(entry,dict(error='missing')))

    def test_delayed_entry_and_early_close(self):
        days = [dict(date='2026-12-18',open='09:30'),dict(date='2026-12-24',close='13:00')]
        with TemporaryDirectory() as folder, patch('finance_ai.ownership_quotes.snapshot') as fetch:
            fetch.side_effect = lambda m,t: dict(time=t.isoformat(),error='missing',passed=False)
            def run(now):
                return review(None,days,datetime.fromisoformat(now+'+00:00'),Path(folder))
            self.assertFalse(run('2026-12-18T14:50:59'))
            self.assertIn('entry',run('2026-12-18T14:51:00'))
            self.assertNotIn('exit',run('2026-12-24T18:15:54'))
            self.assertFalse(run('2026-12-24T18:16:00')['comparison']['passed'])
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(fetch.call_args.args[1].isoformat(),'2026-12-24T12:59:55-05:00')
