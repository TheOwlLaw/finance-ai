from datetime import datetime, timedelta, timezone
from unittest import TestCase

from analysis.entry_cadence import schedules, replay


class TimingTests(TestCase):
    def test_interruption_and_end_exclusion(self):
        first = datetime(2026,12,24,tzinfo=timezone.utc)
        checks = [first+timedelta(seconds=s) for s in (0,90,120,240,330,360)]
        self.assertEqual(list(schedules(checks,120)), [(0,90),(0,90)])
        with self.assertRaises(ValueError):
            list(schedules(checks[::-1],120))

    def test_retry_and_submission_cutoff(self):
        counts, waits = replay(["wide","pass","pass"], [(0,1,2),(2,),(0,3)])
        self.assertEqual(counts,dict(first=1,retry=1,miss=1))
        self.assertEqual(waits,[1,2])

    def test_second_leg_retries_only_control_after_pair(self):
        from analysis.entry_cadence import sequential
        ok = datetime(2026,12,28,tzinfo=timezone.utc)
        flags = ["pass","wide","wide","pass"]
        control = [ok,"wide",ok,ok]
        windows = [(0,2),(0,),(1,),(3,),(0,1,2)]
        self.assertEqual(sequential(flags,control,windows,1),
                         dict(control_retry=2,control_unavailable=1,no_pair=1,too_late=1))
        self.assertEqual(sequential(flags,control,[(0,)],2),dict(ready=1))
        with self.assertRaises(ValueError):
            sequential(flags,control,[(2,0)],1)
        with self.assertRaises(ValueError):
            sequential(flags,control,[(0,)],-1)
