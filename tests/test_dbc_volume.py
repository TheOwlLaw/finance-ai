from datetime import datetime, timezone
from unittest import TestCase
from analysis.dbc_volume import balance, volumes


class VolumeTest(TestCase):
    def test_direction_and_weight_can_disagree(self):
        days = list(range(22))
        prices = {d:{"c":100+min(d,12)-max(0,d-12)} for d in days}
        volume = {d:1 if d<=12 else 2 for d in days}
        volume[0] = 9999
        self.assertEqual(balance(days,prices,volume),(3,-.2))
        with self.assertRaises(ValueError):
            balance(days[1:],prices,volume)
        with self.assertRaises(ValueError):
            balance(days,prices,dict.fromkeys(days,0))

    def test_calendar(self):
        t = datetime(2026,12,29,1,tzinfo=timezone.utc)
        days = ["2026-12-28"]
        self.assertEqual(volumes([(t,7)],days),{days[0]:7})
        for rows in ([],[(t,1),(t,2)],[(t,-1)]):
            with self.assertRaises(ValueError):
                volumes(rows,days)
