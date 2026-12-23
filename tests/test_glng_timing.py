from unittest import TestCase

from analysis.glng_timing import compare


class TimingTests(TestCase):
    def test_both_assets_and_boundaries_required(self):
        q = dict(bid=99.95, ask=100.05, time="2026-12-18T15:00:00Z")
        pair = dict(GLNG=q, SPY=q)
        days = {i: dict(Entry=dict(pair, GLNG={"error": "missing"}), Exit=pair)
                for i in range(5)}
        later = dict.fromkeys(days, pair)
        later[1] = dict(pair, SPY=dict(q, time="2026-12-18T14:59:54Z"))
        later[2] = dict(pair, SPY=dict(q, ask=101))
        days[3]["Exit"] = dict(pair, GLNG={"error": "missing"})
        results = compare(days, later, "GLNG")
        self.assertEqual(results["09:35"]["usable"], 0)
        self.assertIsNone(results["09:35"]["median_half_spreads_bps"])
        self.assertEqual(results["10:00"]["usable"], 2)
        self.assertAlmostEqual(results["10:00"]["median_half_spreads_bps"], 10)

    def test_calendar_mismatch(self):
        with self.assertRaises(ValueError):
            compare(dict.fromkeys(range(5)), dict.fromkeys(range(1, 6)), "GLNG")
