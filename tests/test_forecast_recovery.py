import unittest
from unittest.mock import patch

from analysis import forecast_watch as watch
from finance_ai.timeutils import parse_timestamp


class RecoveryTests(unittest.TestCase):
    def test_recovery_after_weekend_and_expiry(self):
        with patch.object(watch, "cycle", return_value=False) as cycle, \
             patch("analysis.trio_forward.snapshot", return_value={"status":"interim"}) as trio, \
             patch.object(watch, "utc_now") as clock:
            clock.return_value = parse_timestamp("2027-02-01T14:00Z")
            self.assertFalse(watch.refresh_all())
            cycle.assert_called_once()
            clock.return_value = parse_timestamp("2027-02-04T00:00Z")
            self.assertFalse(watch.refresh_all())
            cycle.assert_called_once()
            self.assertEqual(trio.call_count, 2)

    def test_late_recovery_never_recreates_a_missed_call(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from analysis.late_target_study import schedule, session
        day, cutoff = list(schedule(Path.cwd()))[-1]
        with TemporaryDirectory() as folder:
            result = session(Path(folder), day, cutoff, parse_timestamp("2027-02-01T14:00Z"),
                             lambda *_: self.fail("Late forecast published"))
            self.assertEqual(result, ("missed", None))
