from pathlib import Path
from unittest import TestCase
from analysis.selector_delay_history import summarize,table


class DelayHistory(TestCase):
    def test_identical_excluded(self):
        row = dict(status="Inconclusive | identical holdings",all_spy=False,lag=0,spy=4,qqq=0)
        stats = summarize([row])
        self.assertIsNone(stats["spy"])
        self.assertEqual(stats["different"],0)

    def test_distinct_spy_tie_retained(self):
        rows = [dict(status="Did not pass",all_spy=True,lag=2,spy=0,qqq=-2),
                dict(status="Passed",all_spy=False,lag=1,spy=3,qqq=1)]
        stats = summarize(rows)
        self.assertEqual((stats["spy_tie"],stats["passed"],stats["spy"]),(1,1,1.5))

    def test_archives(self):
        for row in table(Path(__file__).resolve().parents[1]):
            self.assertEqual(row["QQQ starts"],row["Same holdings"]+row["Different holdings"])
            self.assertLessEqual(row["Passed"],row["Different holdings"])
