from unittest import TestCase
from finance_ai.entry_power import describe,parse_timestamp,timedelta


class PowerTests(TestCase):
    opening = parse_timestamp("2026-12-29T14:30Z")
    active = "2026-12-29T14:20:01+00:00 System awake request active"

    def test_battery_or_unknown_overrides_log(self):
        for ac in (False,None):
            self.assertTrue(describe(self.opening,self.opening,ac,[self.active])[0])

    def test_wake_window(self):
        self.assertFalse(describe(self.opening,self.opening,True,[self.active])[0])
        self.assertIsNone(describe(self.opening,self.opening+timedelta(minutes=20),True,[]))
        before = describe(self.opening,self.opening-timedelta(hours=1),True,[self.active])
        self.assertIn("not been confirmed",before[1])

    def test_release_failure_and_unrelated_entries(self):
        for logs in ([],["bad"],[self.active.replace("14:20","14:19")],
                     [self.active.replace("14:20","14:31")],
                     [self.active,"2026-12-29T14:22Z Released"],
                     ["2026-12-29T14:21Z Windows rejected system wake request"]):
            self.assertTrue(describe(self.opening,self.opening,True,logs)[0])
