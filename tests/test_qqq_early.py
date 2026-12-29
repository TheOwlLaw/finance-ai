from unittest import TestCase
from analysis.qqq_early import sample,index


class EarlyTests(TestCase):
    def setUp(self):
        days = [dict(date="2026-11-25",close="16:00"),dict(date="2026-11-27",open="09:30",close="13:00")]
        def rows(q):
            return [dict(t="2026-11-25T20:59:00Z",c=100),
                    dict(t="2026-11-27T12:34:00Z",c=99 if q else 100),
                    dict(t="2026-11-27T12:35:00Z",c=110),
                    dict(t="2026-11-27T14:35:00Z",o=100,c=108),
                    dict(t="2026-11-27T17:59:00Z",c=102 if q else 100)]
        self.data = dict(days=days,bars=dict(QQQ=rows(True),SPY=rows(False)))

    def test_exact_minutes_and_early_close(self):
        (_,signal,gap), = sample(self.data)
        self.assertAlmostEqual(signal,-1)
        self.assertAlmostEqual(gap,2*.999/1.001)

    def test_no_later_substitution(self):
        del self.data["bars"]["QQQ"][1]
        (_,signal,gap), = sample(self.data)
        self.assertIsNone(signal)
        self.assertIsNotNone(gap)

    def test_duplicate(self):
        rows = self.data["bars"]["QQQ"]
        with self.assertRaises(ValueError):
            index(rows+rows)
