from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from analysis.news_remaining import decide, n, ROOT


class RemainingNewsTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.t = n.parse_timestamp("2026-12-29T16:04Z")
        self.pair = dict(trader=self.t.isoformat(),identity="same")
        self.broker = Mock()
        self.market = Mock(feed="sip")
        bars = [dict(t=(self.t+i*n.MIN).isoformat(),o=100) for i in range(6)]
        self.market.adjusted_minutes_batch.return_value = dict(SPY=bars, COST=bars[:-1]+[dict(bars[-1],o=101)])

    def run_at(self,minute):
        now = self.t+minute*n.MIN
        self.broker.clock.return_value = dict(timestamp=now.isoformat())
        with patch.object(n,"utc_now",return_value=now):
            return decide(self.root,"COST",self.pair,now,(self.broker,self.market))

    def test_no_retroactive_registration(self):
        self.assertEqual(self.run_at(21)["Status"],"Awaiting signal")
        self.assertEqual(self.run_at(50)["Status"],"Missed")
        self.market.adjusted_minutes_batch.assert_not_called()
        self.assertFalse((self.root/ROOT).exists())

    def test_frozen_before_entry(self):
        self.assertEqual(self.run_at(22)["Pick"],"COST")
        self.assertEqual(self.run_at(60)["Pick"],"COST")
        self.market.adjusted_minutes_batch.assert_called_once()
        self.pair = dict(self.pair,identity="different")
        with self.assertRaises(ValueError):
            self.run_at(61)

    def test_late_response_rejected(self):
        now = self.t+50*n.MIN
        self.broker.clock.return_value = dict(timestamp=now.isoformat())
        with patch.object(n,"utc_now",return_value=now),self.assertRaises(ValueError):
            decide(self.root,"COST",self.pair,now-n.MIN,(self.broker,self.market))
        self.assertFalse((self.root/ROOT).exists())

    def test_incomplete_series_is_not_filled(self):
        del self.market.adjusted_minutes_batch.return_value["COST"][2]
        self.assertIn("Missing COST minute data at 16:06 UTC",self.run_at(22)["Status"])
        self.assertFalse((self.root/ROOT/"COST.json").exists())
        row = decide(self.root,"COST",self.pair,self.t+51*n.MIN)
        self.assertIn("Missed",row["Status"])
        self.assertIn("16:06",row["Status"])
