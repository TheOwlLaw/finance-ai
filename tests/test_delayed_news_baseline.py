from unittest import TestCase
from analysis.delayed_news_baseline import summarize


class SameClockTests(TestCase):
    def test_missing_scores_and_flat_signals_are_excluded(self):
        values = [(-1,-.3,-.5),(-2,.1,-.1),(0,4,3),(1,None,None),(1,.25,.05)]
        rows = [dict(date=str(i),SPY=v) for i,v in enumerate(values)]
        groups = summarize(rows,"SPY")
        self.assertEqual(groups[-1]["n"],2)
        self.assertEqual(groups[-1]["correct"],1)
        self.assertAlmostEqual(groups[-1]["avg"],-.1)
        self.assertAlmostEqual(groups[-1]["net"],-.3)
        self.assertEqual(groups[-1]["omit_one"],(-.3,.1))
        self.assertEqual(groups[1]["correct"],1)
        self.assertIsNone(groups[1]["omit_one"])

    def test_duplicate_day(self):
        with self.assertRaises(ValueError):
            summarize([dict(date="a",SPY=(1,1,1))]*2,"SPY")
