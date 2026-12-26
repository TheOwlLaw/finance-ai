import unittest

from finance_ai.entry_delay import opens, shift


class EntryDelayTests(unittest.TestCase):
    def test_session_minutes_across_dst(self):
        for day,hour in [('2025-01-02','14'),('2025-07-01','13')]:
            rows = [dict(t=f'{day}T{hour}:35:00Z',o=123)]
            self.assertEqual(opens(day,rows), {5:123})
            with self.assertRaises(ValueError):
                opens(day,rows+rows)
            with self.assertRaises(ValueError):
                opens(day,[dict(t=f'{day}T{hour}:45:00Z',o=123)])

    def test_scale_open_only(self):
        bars = {'X':{'day':dict(o=50,c=55)}}
        changed, missing = shift(bars,{('X','day'):{0:100,5:102}},5)
        self.assertEqual(changed['X']['day'],dict(o=51,c=55))
        self.assertFalse(missing)
        self.assertEqual(bars['X']['day']['o'],50)

    def test_missing_open_or_delayed_minute_invalidates_scenario(self):
        for values in ({0:100},{5:102},{}):
            self.assertEqual(shift({'X':{}},{('X','day'):values},5),(None,[['X','day']]))
