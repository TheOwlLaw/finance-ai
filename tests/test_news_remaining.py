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

    def gap_run(self,minute):
        now = self.t+minute*n.MIN
        self.broker.clock.return_value = dict(timestamp=now.isoformat())
        with patch.object(n,"utc_now",return_value=now):
            return decide(self.root,"COST",self.pair,now,(self.broker,self.market),study_gaps=True)

    def test_endpoint_score_excluded_from_main(self):
        from analysis.news_forward import summary
        del self.market.adjusted_minutes_batch.return_value["COST"][2]
        self.assertEqual(self.gap_run(22)["Endpoint Pick"],"COST")
        self.assertEqual(self.gap_run(23)["Endpoint Pick"],"COST")
        score = dict(status="measured",direction_correct=True,price_gap_pp=.5,spread_only_pp=.4,stock_net_pp=.2,rule_pp=.2)
        with patch.object(n,"capture",return_value=score):
            row = self.gap_run(100)
        self.assertEqual(row["Status"],"Missed")
        self.assertEqual(row["Endpoint Pick net vs SPY (pp)"],.2)
        self.assertIsNone(summary([row]))
        self.assertNotIn("Pick",row)

    def test_recovered_primary_preempts_endpoint(self):
        prices = self.market.adjusted_minutes_batch.return_value["COST"]
        item = prices.pop(2)
        self.assertIn("Endpoint Pick",self.gap_run(22))
        prices.insert(2,item)
        self.assertEqual(self.gap_run(25)["Pick"],"COST")
        self.assertNotIn("Endpoint Pick",self.gap_run(51))

    def test_no_endpoints_no_alternate(self):
        del self.market.adjusted_minutes_batch.return_value["SPY"][0]
        self.assertNotIn("Endpoint Pick",self.gap_run(22))
        self.assertNotIn("Endpoint Pick",self.gap_run(51))
