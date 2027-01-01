from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from analysis.entry_watch import upcoming, refresh
from finance_ai.timeutils import parse_timestamp


class EntryWatch(TestCase):
    days = [dict(date=d,open="09:30",close=c) for d,c in
            [("2026-12-24","13:00"),("2026-12-28","16:00"),("2026-12-29","16:00")]]
    now = parse_timestamp("2026-12-25T00:00:00Z")
    plan = dict(strategy=dict(symbols=["DBC"]),benchmark="SPY")

    def test_moves_forward_without_backfilling(self):
        due, opening = upcoming(self.days,self.now)
        self.assertEqual(due.hour,13)
        later = upcoming(self.days,opening-timedelta(minutes=5))
        self.assertEqual(later[0].date(),opening.date())
        self.assertEqual(later[1].day,29)
        self.assertIsNone(upcoming(self.days,later[1]))

    @patch("analysis.entry_watch.utc_now")
    @patch("analysis.entry_watch.inspect")
    def test_check_recheck_block_and_recover(self,inspect,clock):
        due, opening = upcoming(self.days,self.now)
        data = dict(status="preflight_passed", signal_session="2026-12-24",
                    next_open=opening.isoformat(),quote="pending_entry_window",failed=[],target="DBC")
        inspect.return_value = data
        with TemporaryDirectory() as tmp:
            def check(now):
                clock.return_value = now
                return refresh(Path(tmp),due,opening,now,self.plan)
            self.assertEqual(check(due-timedelta(seconds=1)),"outside")
            self.assertEqual(check(self.now),"preflight_passed")
            self.assertEqual(check(opening-timedelta(minutes=11)),"current")
            inspect.return_value = dict(data,status="preflight_blocked",failed=["execution_enabled"])
            self.assertEqual(check(opening-timedelta(minutes=10)),"preflight_blocked")
            self.assertEqual(check(opening-timedelta(minutes=9)),"recent")
            inspect.return_value = data
            self.assertEqual(check(opening-timedelta(minutes=8)),"preflight_passed")
            self.assertEqual(check(opening-timedelta(minutes=6)),"current")
            self.assertEqual(check(opening),"outside")
            self.assertEqual(inspect.call_count,3)

    @patch("analysis.entry_watch.utc_now")
    @patch("analysis.entry_watch.inspect")
    def test_interrupted_report_requires_fresh_check(self,inspect,clock):
        from finance_ai.entry_report import readiness
        due,opening = upcoming(self.days,self.now)
        clock.return_value = self.now
        inspect.return_value = dict(status="preflight_passed",signal_session="2026-12-24",
                                    next_open=opening.isoformat(),quote="pending_entry_window",failed=[],target="DBC")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            refresh(root,due,opening,self.now,self.plan)
            path = root/"logs/entry-20261228.log"
            original = path.read_bytes()+b'{"checked":'
            path.write_bytes(original)
            inspect.return_value = dict(inspect.return_value,status="preflight_blocked",failed=["execution_enabled"])
            self.assertEqual(refresh(root,due,opening,self.now,self.plan),"preflight_blocked")
            self.assertTrue(path.read_bytes().startswith(original+b"\n"))
            note,preview = readiness(root,opening.isoformat(),self.now,self.plan)
            self.assertEqual(note[0],"warning")
            self.assertIsNone(preview)
            self.assertEqual(inspect.call_count,2)

    @patch("analysis.entry_watch.inspect")
    def test_wrong_session_and_corrupt_complete_record_fail_closed(self,inspect):
        import json
        due,opening = upcoming(self.days,self.now)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"logs").mkdir()
            path = root/"logs/entry-20261228.log"
            for date,tail in [(opening+timedelta(days=1),""),(opening,'{"checked":\n')]:
                path.write_text(json.dumps(dict(due=due.isoformat(),opening=date.isoformat()))+"\n"+tail)
                with self.assertRaises(ValueError):
                    refresh(root,due,opening,self.now,self.plan)
            inspect.assert_not_called()
