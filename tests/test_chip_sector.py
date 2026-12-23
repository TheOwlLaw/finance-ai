from unittest import TestCase
from analysis.chip_sector import QUERY, classify, screen


class SectorTests(TestCase):
    def test_absolute_gap_and_missing_control(self):
        from analysis.sector_event import gaps
        bars = {s: [dict(t="2026-12-24T05:00:00Z", o=100, c=c)]
                for s, c in (("SOXX", 97), ("SPY", 99))}
        self.assertAlmostEqual(gaps(bars, ["2026-12-24"])[0], 2)
        bars["SPY"] = []
        with self.assertRaises(ValueError):
            gaps(bars, ["2026-12-24"])

    def test_requires_attribution_and_policy(self):
        self.assertIsNone(classify("Trump discusses chip exports - A"))
        self.assertIsNone(classify("Trump to veto chip export bill? - A"))
        self.assertIsNone(classify("Chip export controls tightened - Trump"))
        self.assertTrue(classify("Senate passes chip export bill - A"))

    def test_unique_fresh_outlets(self):
        def row(title, hour=10):
            return dict(title=title, published=f"Wed, 23 Dec 2026 {hour:02d}:00:00 GMT")
        report = dict(query=QUERY, observed="2026-12-23T16:00:00Z", review=[
            row("Senate passes chip export bill - A"),
            row("Senate passes chip export bill! - B"),
            row("Trump opposes chip export limits - B", 9),
            row("Trump backs chip export limits - C", 17)])
        self.assertEqual(screen(report), dict(fresh_titles=1, outlets=1, late=1,
                                              invalid=1, review_soxx=False))
        report["review"].append(row("Trump discusses semiconductor export controls - C"))
        self.assertTrue(screen(report)["review_soxx"])
