from unittest import TestCase
from analysis.dbc_overnight import exit_time, stamp, MIN


class OvernightTests(TestCase):
    def test_exit_waits_for_both_and_stops(self):
        day = dict(date="2026-12-28",close="16:00")
        t = stamp(day,"close")-10*MIN
        series = {"DBC":{t+MIN:1,t+4*MIN:1},"SPY":{t:1,t+4*MIN:1}}
        self.assertEqual(exit_time(series,day),t+4*MIN)
        del series["SPY"][t+4*MIN]
        with self.assertRaises(ValueError):
            exit_time(series,day)
