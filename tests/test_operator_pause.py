import tempfile
from pathlib import Path
from unittest import TestCase

from finance_ai.storage import Database
from finance_ai.operator_pause import change, token


class OperatorTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Database(Path(folder.name)/"test.sqlite3")
        self.db.initialize()

    def test_stale_resume_and_recovery(self):
        db = self.db
        self.assertIsNone(token(db))
        self.assertTrue(change(db))
        old = token(db)
        self.assertTrue(db.execution_frozen())
        db.set_execution_frozen(True, "broker reconciliation mismatch")
        db.clear_execution_freeze_if_reason("broker reconciliation mismatch")
        self.assertTrue(db.execution_frozen())
        self.assertTrue(change(db, old))
        self.assertFalse(db.execution_frozen())
        change(db)
        self.assertFalse(change(db, old))
        self.assertTrue(db.execution_frozen())

    def test_never_release_independent_hold(self):
        db = self.db
        db.freeze_for_provider_failure()
        change(db)
        change(db, token(db))
        self.assertTrue(db.execution_frozen())
        self.assertTrue(db.clear_execution_freeze_if_reason("official provider health failure"))
        change(db)
        db.set_execution_frozen(True, "integrity failure")
        change(db, token(db))
        self.assertTrue(db.execution_frozen())

    def test_comparison(self):
        from finance_ai.control_ui import curve
        snap = dict(report=dict(comparison_status="awaiting_fills"))
        self.assertTrue(curve(snap).empty)
        snap.update(plan=dict(initial_cash_each_leg=200), comparison_marks=[
            dict(observed_at="2026-12-24T16:00:00Z",strategy_equity=206,control_equity=198)])
        snap["report"]["comparison_status"] = "measured"
        frame = curve(snap)
        self.assertAlmostEqual(frame.Strategy.iloc[0], 3)
        self.assertAlmostEqual(frame.SPY.iloc[0], -1)

    def test_control_page(self):
        from streamlit.testing.v1 import AppTest
        from unittest.mock import patch
        snap = dict(report=dict(status="armed", comparison_status="awaiting_fills"),
                    signal=None, orders=[], plan=dict(initial_cash_each_leg=100,evaluation_sessions=63))
        app = AppTest.from_string(f"""
from pathlib import Path
from finance_ai.control_ui import render
render(Path({str(self.db.path)!r}),Path.cwd())
""", default_timeout=90)
        with (
            patch("finance_ai.control_ui.read_trial_snapshot",return_value=snap),
            patch("finance_ai.control_ui.studies",return_value=[]),
            patch("finance_ai.control_ui.runtime_snapshot",return_value=dict(status="running")),
        ):
            app.run()
            self.assertFalse(app.exception)
            app.button[1].click().run()
            self.assertTrue(self.db.execution_frozen())
            self.assertTrue(app.button[1].disabled)
            app.checkbox[0].check().run()
            app.button[1].click().run()
            self.assertFalse(app.exception)
            self.assertFalse(self.db.execution_frozen())
