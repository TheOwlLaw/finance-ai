from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


def panel():
    from pathlib import Path
    from finance_ai.chip_report import render_chip
    render_chip(Path.cwd())


class ChipPanel(TestCase):
    def test_registered_panel(self):
        from finance_ai.chip_report import snapshot
        from finance_ai.timeutils import parse_timestamp
        state = snapshot(Path(__file__).resolve().parents[1], parse_timestamp("2026-12-22T18:00:00Z"))
        self.assertEqual(state["completed"], 0)
        self.assertEqual(state["next"].isoformat(), "2026-12-23T16:16:00-05:00")

    def test_incomplete_and_final(self):
        data = dict(completed=4, ready=5, total=5, through="2026-12-29", next=None,
                    returns=dict(NVDA=-.02, SOXX=.01, SPY=0),
                    excess=dict(SOXX=-.03, SPY=-.02), trails_both=None)
        with patch("finance_ai.chip_report.snapshot", return_value=data):
            app = AppTest.from_function(panel).run(timeout=30)
            self.assertFalse(app.exception)
            self.assertEqual(len(app.warning), 1)
            self.assertEqual(len(app.metric), 3)
            self.assertFalse(any("Prediction matched" in m.value for m in app.markdown))
            data.update(completed=5, trails_both=True, through="2026-12-30")
            app.run(timeout=30)
            self.assertFalse(app.warning)
            self.assertTrue(any("Prediction matched" in m.value for m in app.markdown))
