from unittest import TestCase
from finance_ai.weekly_breadth import rebounding, summarize, independent_starts


class WeeklyTests(TestCase):
    def test_order_of_filtering(self):
        days=list(range(30))
        prices={'SPY':{d:dict(c=101 if d==6 else 100) for d in days}}
        weak=[5,6,26]
        self.assertFalse(rebounding(5,days,prices))
        self.assertTrue(rebounding(6,days,prices))
        self.assertEqual(independent_starts(weak),[5,26])
        self.assertEqual(independent_starts([i for i in weak if rebounding(i,days,prices)]),[6])

    def test_relative_not_absolute(self):
        row = dict(spy=.02,dbc=.01,ief=.02,momentum=0,shadow=.03)
        self.assertEqual(summarize([row])['dbc'],(0,-1))
        self.assertEqual(summarize([row])['ief'],(0,0))
        self.assertEqual(summarize([])['shadow'],(0,None))
