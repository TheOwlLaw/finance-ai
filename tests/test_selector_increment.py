from unittest import TestCase
from analysis.selector_increment_results import aligned


class IncrementTests(TestCase):
    def test_combined_skew(self):
        data = {"DBC":{"time":"2026-12-29T14:34:49Z"},"SPY":{"time":"2026-12-29T14:34:59Z"}}
        self.assertTrue(aligned(data,{"max_mark_skew_seconds":10}))
        data["QQQ"] = {"time":"2026-12-29T14:34:48Z"}
        self.assertFalse(aligned(data,{"max_mark_skew_seconds":10}))
