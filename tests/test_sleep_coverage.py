import unittest
from datetime import timedelta
from finance_ai.sleep_coverage import coverage, summarize, parse_timestamp


class SleepTests(unittest.TestCase):
    def test_union_and_boundaries(self):
        start = parse_timestamp('2026-12-17T14:35:00Z')
        m = timedelta(minutes=1)
        end = start+10*m
        self.assertEqual(coverage(start,end,[(start-m,start),(end,end+m)]),'no_sleep_recorded')
        self.assertEqual(coverage(start,end,[(start,start+6*m)]*2),'partial_sleep')
        self.assertEqual(coverage(start,end,[(start+4*m,end),(start-m,start+5*m)]),'fully_asleep')
        with self.assertRaises(ValueError):
            coverage(start,end,[(end,start)])

    def test_early_close_and_daylight_time(self):
        day = dict(date='2026-07-01',open='09:30',close='13:00')
        plan = dict(entry_window_start_minutes_after_open=5,entry_window_end_minutes_after_open=15)
        spans = [(parse_timestamp('2026-07-01T12:00:00Z'),parse_timestamp('2026-07-01T13:45:00Z')),
                 (parse_timestamp('2026-07-01T16:45:00Z'),parse_timestamp('2026-07-01T16:55:00Z'))]
        row = summarize([day],spans,plan)[day['date']]
        self.assertEqual(row, dict(trial='fully_asleep',midday='no_sleep_recorded',near_close='fully_asleep'))
        with self.assertRaises(ValueError):
            summarize([day],spans[1:],plan)


class EntryAuditTests(unittest.TestCase):
    def test_window_boundaries_and_duplicate_logs(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from finance_ai.sleep_coverage import entry_audit, trial_checks
        with TemporaryDirectory() as folder:
            log = Path(folder) / "worker.log"
            log.write_text('broken\n{"runtime_stage":"prospective_trial","observed_at":"2026-12-22T14:35:00Z"}\n'
                           '{"runtime_stage":"prospective_trial","observed_at":"2026-12-22T14:45:00Z"}\n')
            checks = trial_checks([log, log])
        plan = dict(entry_window_start_minutes_after_open=5, entry_window_end_minutes_after_open=15)
        days = [dict(date="2026-12-22", open="09:30")]
        self.assertEqual(list(entry_audit(days, [], plan, checks, checks[0])), [])
        self.assertEqual(list(entry_audit(days, [], plan, checks, checks[1])),
                         [("2026-12-22", "no_sleep_recorded", 1)])


class ActivityTests(unittest.TestCase):
    def test_activity_distinguishes_silence_from_missed_trial(self):
        from finance_ai.sleep_coverage import activity_window
        start = parse_timestamp("2026-12-23T14:35:00Z")
        end = start + timedelta(minutes=10)
        self.assertEqual(activity_window([start, end], start, end), "stage starts = 1")
        gap = activity_window([start - timedelta(seconds=1), end], start, end)
        self.assertIn("09:34:59", gap)
        self.assertIn("09:45:00", gap)
        self.assertIn("unknown", activity_window([], start, end))
