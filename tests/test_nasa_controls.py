from unittest import TestCase
from finance_ai.nasa_controls import context


class ContextTests(TestCase):
    def test_no_event_in_controls_and_matching_ignores_event_close(self):
        days = list(range(254))
        prices = {s:{d:dict(o=100,c=100) for d in days} for s in ('ABC','SPY')}
        prices['ABC'][252]['o'] = 110
        prices['ABC'][253] = dict(o=110,c=121)
        first = context(days,prices,'ABC')
        self.assertEqual(first['controls'][0]['day'],252)
        self.assertAlmostEqual(first['event']['net'],1.1*999/1001-1)
        self.assertEqual(first['prior']['at_least'],0)
        prices['ABC'][253]['c'] = 50
        second = context(days,prices,'ABC')
        self.assertEqual(first['controls'],second['controls'])
        self.assertEqual(second['prior']['at_least'],252)
        self.assertEqual(second['similar']['at_least'],20)

    def test_incomplete_or_duplicate_sessions(self):
        for days in (list(range(253)),list(range(253))+[252]):
            with self.assertRaises(ValueError):
                context(days,{},'ABC')
