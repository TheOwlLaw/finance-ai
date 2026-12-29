import unittest
from analysis.dbc_spy_premarket import observations


class SpyFallbackTests(unittest.TestCase):
    def setUp(self):
        sessions = [dict(date="2026-12-"+d, open="09:30", close="16:00") for d in ("28", "29")]
        self.dbc = [dict(t="2026-12-29T14:35Z", o=100), dict(t="2026-12-29T20:50Z", o=102)]
        self.spy = [dict(t="2026-12-28T20:59Z", c=100), dict(t="2026-12-29T14:09Z", c=99),
                    dict(t="2026-12-29T14:10Z", c=105), self.dbc[0], dict(t="2026-12-29T20:50Z", o=101)]
        self.saved = dict(sessions=sessions, data=dict(DBC=self.dbc, SPY=self.spy))

    def test_later_print_does_not_change_signal_or_coverage(self):
        self.dbc.append(self.spy[2])
        row, = observations(self.saved)
        self.assertEqual(row[:3], ("2026-12-29", True, -1))
        self.assertAlmostEqual(row[3], 1)
        self.dbc.append(self.spy[1])
        self.assertFalse(next(observations(self.saved))[1])

    def test_no_forward_fill(self):
        self.dbc.pop()
        self.assertIsNone(next(observations(self.saved))[3])
        self.spy.pop(1)
        self.assertEqual(list(observations(self.saved)), [])
