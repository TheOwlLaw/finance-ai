import copy
import json
from pathlib import Path
import tempfile
import unittest

from finance_ai.official_trades import EXAMPLE, TradeMonitor, assess, validate_records


class OfficialTradeTests(unittest.TestCase):
    def setUp(self):
        self.row = copy.deepcopy(EXAMPLE[0])

    def test_explainable_score(self):
        result = assess(self.row, [self.row])
        self.assertEqual(result["score"], 65)
        self.assertEqual(result["priority"], "Elevated")
        self.assertEqual(len(result["flags"]), 3)

    def test_event_after_window_and_unknown_context(self):
        self.row["event"]["date"] = "2026-01-20"
        self.assertEqual(assess(self.row, [self.row])["score"], 30)
        self.row.pop("event")
        self.assertIn("No linked event", assess(self.row, [self.row])["missing_context"])

    def test_no_flags_does_not_clear_trade(self):
        self.row.pop("event")
        self.row.update(amount_low=1000, disclosed_date="2026-02-19")
        self.assertEqual(assess(self.row, [self.row])["score"], 0)

    def test_repetition_ignores_future_and_other_owners(self):
        second = dict(self.row, id="2", trade_date="2026-01-04")
        third = dict(self.row, id="3", trade_date="2026-01-03")
        self.assertEqual(assess(self.row, [self.row, second, third])["score"], 85)
        third["trade_date"] = "2026-01-06"
        self.assertEqual(assess(self.row, [self.row, second, third])["score"], 65)
        third.update(trade_date="2026-01-03", owner="Another owner")
        self.assertEqual(assess(self.row, [self.row, second, third])["score"], 65)

    def test_rejects_invalid_inputs(self):
        for changes in ({"source_url": "javascript:alert(1)"}, {"trade_date": "2099-01-01"},
                        {"amount_low": -1}, {"amount_high": 2}, {"amount_low": True},
                        {"relationship": "spouse"}, {"owner": "Someone else"},
                        {"event": {"title": "Bad event"}}, {"disclosed_date": "2025-01-01"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_records(json.dumps([dict(self.row, **changes)]).encode())

    def test_atomic_idempotent_import_and_review_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "monitor.sqlite3"
            monitor = TradeMonitor(path)
            payload = json.dumps([self.row]).encode()
            self.assertEqual(monitor.import_records(payload), 1)
            self.assertEqual(monitor.import_records(payload), 0)
            with self.assertRaises(ValueError):
                monitor.import_records(json.dumps([dict(self.row, id="new"), dict(self.row, amount_low=3)]).encode())
            self.assertEqual(len(monitor.rows()), 1)
            monitor.review(self.row["id"], "Investigating", "Check source")
            monitor.review(self.row["id"], "Explained", "Scheduled plan documented")
            reopened = TradeMonitor(path)
            self.assertEqual(len(reopened.reviews()), 2)
            self.assertEqual(reopened.reviews()[0]["status"], "Explained")
            self.assertEqual(len(reopened.rows()[0]["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
