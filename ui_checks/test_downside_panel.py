from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from analysis.downside_trial import run
from finance_ai.downside_report import NAME, SOURCE, snapshot
from finance_ai.timeutils import parse_timestamp


def panel():
    from pathlib import Path
    from finance_ai.downside_report import render_downside
    render_downside(Path.cwd())


class TrialPanel(TestCase):
    def test_short_session(self):
        data = snapshot(Path.cwd(), parse_timestamp("2026-12-24T18:15:59Z"))
        self.assertEqual(data["ready"], 0)
        self.assertEqual(data["next"].isoformat(), "2026-12-24T13:16:00-05:00")

    def test_untrusted_history(self):
        with TemporaryDirectory() as tmp, patch("analysis.downside_trial.clients") as clients:
            root = Path(tmp)
            folder = root/"research_runs"/NAME
            folder.mkdir(parents=True)
            (root/SOURCE).parent.mkdir()
            (root/SOURCE).write_bytes(Path(SOURCE).read_bytes())
            (folder/"history.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "History changed"):
                run(root)
            (root/SOURCE).write_text('{"payload":{}}')
            with self.assertRaisesRegex(ValueError, "Invalid forecast"):
                run(root)
            clients.assert_not_called()

    def test_no_early_win_and_tie_misses(self):
        data = dict(ready=21, completed=20, total=21, through="2027-01-25",
                    returns=dict(SPY=.01, QQQ=.01), spy_minus_qqq=0, next=None)
        with patch("finance_ai.downside_report.snapshot", return_value=data):
            app = AppTest.from_function(panel).run(timeout=30)
            self.assertFalse(app.exception)
            self.assertTrue(app.warning)
            self.assertFalse(any("Forecast" in m.value for m in app.markdown))
            data.update(completed=21, through="2027-01-26")
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Forecast missed" in m.value for m in app.markdown))
