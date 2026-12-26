import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from finance_ai.disclosure_returns import compare, cutoff, parse_timestamp


class DisclosureReturns(unittest.TestCase):
    def setUp(self):
        self.row = dict(symbol="COST", action="purchase", imported_at="2026-11-07T02:00Z",
                        disclosed_date="2026-10-02")
        self.broker, self.market = Mock(), Mock()
        self.broker.clock.return_value = {"timestamp":"2026-12-23T21:30Z"}
        days = [date(2026,11,9)+timedelta(days=i) for i in range(29)]
        self.days = [d.isoformat() for d in days if d.weekday()<5]
        self.broker.calendar.return_value = [dict(date=d, close="16:00") for d in self.days]
        self.raw = {s: [dict(t=d+"T05:00Z",o=100,c=110 if s=="COST" else 100)
                        for d in self.days] for s in ("COST","SPY")}
        self.market.daily_bars_batch.return_value = self.raw

    def run_check(self):
        with patch("finance_ai.disclosure_returns.clients",return_value=(self.broker,self.market)), \
             patch("finance_ai.disclosure_returns.utc_now",return_value=parse_timestamp(self.broker.clock()["timestamp"])):
            return compare(self.row)

    def test_later_date_and_demo(self):
        self.assertEqual(str(cutoff(self.row)), "2026-11-06")
        self.assertEqual(str(cutoff(dict(self.row,disclosed_date="2026-11-07"))),"2026-11-07")
        self.assertIsNone(cutoff(dict(self.row, imported_at=None)))
        self.assertIsNone(cutoff(dict(self.row, action="sale")))

    def test_matched_costs_and_missing_bar(self):
        result = self.run_check()
        self.assertEqual(self.broker.calendar.call_args.args[0],"2026-11-07")
        self.assertAlmostEqual(result["gap_pp"],100*(1.1*.999/1.001-1))
        self.raw["SPY"].pop(5)
        with self.assertRaises(ValueError):
            self.run_check()

    def test_pending(self):
        self.broker.clock.return_value = {"timestamp":"2026-11-10T15:00Z"}
        self.assertNotIn("gap_pp", self.run_check())
        self.market.daily_bars_batch.assert_not_called()
