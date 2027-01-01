from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from finance_ai import open_comparison as oc


class OpenComparison(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/oc.ROOT).mkdir(parents=True)
        self.days = [dict(date='2026-12-'+d,open='09:30') for d in ('18','21','22')]
        self.now = oc.parse_timestamp('2026-12-22T16:00:00Z')
        self.market = Mock(feed='sip')
        self.broker = Mock()
        self.broker.calendar.return_value = self.days
        self.broker.clock.return_value = dict(timestamp=self.now.isoformat())
        for key,value in dict(calendar=Mock(return_value=self.days), utc_now=lambda:self.now,
                              sleep=Mock(), clients=lambda:(self.broker,self.market)).items():
            self.enterContext(patch.object(oc,key,value))

    def test_backfill_gaps_and_costs(self):
        def quotes(bid):
            return {s:dict(ask=100,bid=bid if s=='QQQ' else 100) for s in oc.PLAN['symbols']}
        with patch.object(oc,'boundary',side_effect=[quotes(100),oc.MissingQuote('spread'),quotes(110)]) as fetch:
            self.assertTrue(oc.cycle(self.root))
            self.assertTrue(oc.cycle(self.root))
            self.assertEqual(fetch.call_count,3)
            self.assertEqual(fetch.call_args_list[0].args[1].minute,35)
        rows = oc.history(self.root)
        self.assertEqual(rows[1]['Status'],'Mark unavailable')
        self.assertAlmostEqual(rows[2]['50/50'],100*(1.05*.999/1.001-1),places=4)

    def test_no_late_entry(self):
        with patch.object(oc,'boundary',side_effect=oc.MissingQuote('missing')) as fetch:
            self.assertTrue(oc.cycle(self.root))
            self.assertTrue(oc.cycle(self.root))
            fetch.assert_called_once()
        self.assertEqual(oc.history(self.root)[0]['Status'],'Entry unavailable')

    def test_no_early_read(self):
        self.now = oc.parse_timestamp('2026-12-18T14:50:59Z')
        self.assertFalse(oc.cycle(self.root))
        self.broker.clock.assert_not_called()
