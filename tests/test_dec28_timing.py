from unittest import TestCase
from analysis.dec28_timing import compare


def sample(stock=100, spy=100, second=0):
    def quote(ask, sec):
        return dict(time=f"2026-12-21T14:35:{sec:02d}Z", ask=ask, bid=ask-.01)
    return dict(XRN=quote(stock, second), SPY=quote(spy, 0))


class TimingTests(TestCase):
    def test_market_move_and_relative_discount(self):
        self.assertEqual(compare("XRN", sample(), sample(105,105))[2], 0)
        self.assertAlmostEqual(compare("XRN", sample(), sample(99))[2], -100)

    def test_wide_and_unsynced(self):
        wide = sample()
        wide["XRN"]["bid"] = 90
        self.assertEqual(compare("XRN", sample(), wide)[1:], (False,0))
        self.assertEqual(compare("XRN", sample(), sample(second=6))[1:], (False,None))
        self.assertEqual(compare("XRN", sample(second=6), sample())[1:], (True,None))
        missing = sample()
        missing["SPY"] = dict(error="unavailable")
        self.assertEqual(compare("XRN", sample(), missing)[1:], (False,None))

    def test_spread_only_change(self):
        from analysis.dec28_attribution import components
        first, later = sample(), sample()
        first["XRN"].update(bid=98, ask=102)
        later["XRN"].update(bid=99, ask=101)
        ask, mid, spread, switch = components("XRN", first, later)
        self.assertAlmostEqual(mid, 0)
        self.assertAlmostEqual(ask, spread)
        self.assertLess(ask, 0)
        self.assertGreater(switch, ask)
        self.assertIsNone(components("XRN", sample(second=6), later))
