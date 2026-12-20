import unittest
from analysis.owner_quotes import report, NAMES


class QuoteTests(unittest.TestCase):
    def setUp(self):
        self.q = {s: dict(time="2026-12-18T14:34:59Z", bid=100, ask=100.01)
                  for s in NAMES + ["SPY"]}

    def test_cross_and_equal_dollars(self):
        end = dict(self.q, CLNE=dict(self.q["CLNE"], bid=102, ask=102.01))
        self.assertEqual(report(self.q, end)["IWM"]["excess_bp"]["SPY"], 99.99)
        self.assertNotIn("excess_bp", report(self.q)["JETS"])

    def test_missing_preserves_other_group(self):
        start = dict(self.q, FMAO={"error": "unavailable"})
        rows = report(start, self.q)
        self.assertNotIn("excess_bp", rows["IWM"])
        self.assertFalse(rows["JETS"]["diagnostic_only"])

    def test_cost_and_skew(self):
        start = dict(self.q, DAL=dict(self.q["DAL"], ask=101),
                     IWM=dict(self.q["IWM"], time="2026-12-18T14:34:50Z"))
        rows = report(start, self.q)
        self.assertTrue(rows["IWM"]["diagnostic_only"])
        self.assertTrue(rows["JETS"]["diagnostic_only"])
        self.assertLess(rows["JETS"]["excess_bp"]["SPY"], -90)
