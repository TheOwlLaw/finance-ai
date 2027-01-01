from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.december_entry import reconstruct, read


class DecemberReplay(TestCase):
    @patch("analysis.december_entry.normalize_bars")
    def test_prior_closes_only(self, normalize):
        plan = read("config/paper_trial_v1.json")
        broker, market = Mock(), Mock()
        days = [(date(2026, 12, 18) - timedelta(days=i)).isoformat()
                for i in reversed(range(127))]
        broker.calendar.return_value = [{"date": d} for d in days]
        prices = {s: {d: {"c": 100} for d in days} for s in plan["strategy"]["symbols"]}
        prices["DBC"][days[-1]]["c"] = 105
        normalize.return_value = days, prices
        self.assertEqual(reconstruct(broker, market, plan), "DBC")
        self.assertEqual(market.daily_bars_batch.call_args.args[-1], "2026-12-18T23:59:59Z")
        normalize.return_value = days + ["2026-12-21"], prices
        with self.assertRaises(ValueError):
            reconstruct(broker, market, plan)
        broker.calendar.return_value = broker.calendar.return_value[1:]
        with self.assertRaises(ValueError):
            reconstruct(broker, market, plan)
