import json
import sqlite3
from unittest import TestCase

from analysis.initial_coverage import audit, parse_timestamp


class CoverageTests(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE paper_trial_decisions(trial_id, execution_session, target, status);
            CREATE TABLE paper_trial_orders(trial_id, execution_session, filled_qty REAL);
            CREATE TABLE paper_trial_blocks(trial_id, session, status);
            CREATE TABLE ingestion_runs(started_at);
            INSERT INTO ingestion_runs VALUES ('2026-12-15T14:35:00.000000+00:00');
            INSERT INTO ingestion_runs VALUES ('2026-12-15T14:45:00.000001+00:00');
            INSERT INTO paper_trial_decisions VALUES ('trial','2026-12-15',NULL,'planned');
            INSERT INTO paper_trial_orders VALUES ('trial','2026-12-15',0.5);
            INSERT INTO paper_trial_orders VALUES ('other','2026-12-14',1);
        """)
        self.state = dict(trial_id="trial", armed_at="2026-12-13T12:00:00Z", first_session=None,
                          plan_json=json.dumps(dict(entry_window_start_minutes_after_open=5,
                                                    entry_window_end_minutes_after_open=15)))
        self.days = [dict(date=f"2026-12-{d}", open="09:30") for d in (14, 15, 16)]

    def test_cash_distinct_from_silence(self):
        rows = audit(self.db, self.state, self.days, parse_timestamp("2026-12-16T14:40:00Z"))
        self.assertEqual([r["target"] for r in rows], ["no decision", "cash"])
        self.assertEqual([r["orders_with_fills"] for r in rows], [0, 1])
        self.assertEqual([r["poll_starts"] for r in rows], [0, 1])

    def test_first_session_and_partial_arming(self):
        self.state.update(first_session="2026-12-15", armed_at="2026-12-14T14:36:00Z")
        rows = audit(self.db, self.state, self.days, parse_timestamp("2026-12-17T00:00:00Z"))
        self.assertEqual([r["session"] for r in rows], ["2026-12-15"])

    def test_calendar_is_bound_to_arming(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from finance_ai.initial_coverage import local_rows
        from finance_ai.afternoon_breadth import store
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.db"
            calendar = Path(tmp) / "calendar.json"
            self.db.execute("CREATE TABLE paper_trials(trial_id, armed_at, plan_json, first_session, status)")
            self.db.execute("INSERT INTO paper_trials VALUES (:trial_id,:armed_at,:plan_json,:first_session,'armed')", self.state)
            self.db.commit()
            dest = sqlite3.connect(path)
            self.db.backup(dest)
            dest.close()
            store(calendar, dict(trial="trial", armed=self.state["armed_at"], sessions=self.days,
                                 through="2026-12-16"))
            args = path, calendar, "trial", parse_timestamp("2026-12-17T00:00:00Z")
            self.assertEqual(len(local_rows(*args)[0]), 3)
            changed = sqlite3.connect(path)
            changed.execute("UPDATE paper_trials SET armed_at='2026-12-12T00:00:00Z'")
            changed.commit()
            changed.close()
            with self.assertRaises(ValueError):
                local_rows(*args)
