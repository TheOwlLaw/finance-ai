from datetime import datetime,timedelta,timezone
from unittest import TestCase
from analysis.entry_availability import availability


class Timing(TestCase):
    def setUp(self):
        t = datetime(2026,12,29,tzinfo=timezone.utc)
        self.times = [t+timedelta(seconds=i*100) for i in range(14)]

    def test_half_open_and_freezes(self):
        self.assertEqual(availability(self.times,[True]*14)["minimum"],6)
        result = availability(self.times,[True]*3+[False]*6+[True]*5)
        self.assertEqual(result["minimum"],0)
        self.assertEqual(result["max_gap_s"],700)

    def test_edges_and_alignment(self):
        self.assertEqual(availability(self.times,[False]*14)["minimum"],0)
        self.assertEqual(availability(self.times,[True]+[False]*13)["max_gap_s"],1300)
        for times in (self.times[:4],self.times[::-1],self.times*2):
            with self.assertRaises(ValueError):
                availability(times,[True]*len(times))
        with self.assertRaises(ValueError):
            availability(self.times,[True])
