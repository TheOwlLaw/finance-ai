from unittest import TestCase
from streamlit.testing.v1 import AppTest

SCRIPT = """
from unittest.mock import patch
from finance_ai.official_trades_ui import render_endorsements
from finance_ai.config import Settings
from pathlib import Path
root = Path.cwd()
"""


class EndorsementPanel(TestCase):
    def test_only_measured_predictions_count(self):
        app = AppTest.from_string(SCRIPT+"""
rows = [{"Status":"Measured","vs SPY (pp)":1,"vs peer (pp)":2},
        {"Status":"Measured","vs SPY (pp)":0,"vs peer (pp)":-1},
        {"Status":"Quote checks failed"},{"Status":"Pending"}]
with patch("analysis.endorsement_quotes.report",return_value=dict(rows=rows,missed=1,conflicts=0)) as check:
    render_endorsements(root,None)
    check.assert_called_once_with(root,None,write=False)
""").run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual([m.value for m in app.metric],["+0.500 pp","+0.500 pp","1 / 2"])

    def test_invalid_evidence(self):
        app = AppTest.from_string(SCRIPT+"""
with patch("analysis.endorsement_quotes.report",side_effect=ValueError):
    render_endorsements(root,None)
""").run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(app.warning)
        self.assertFalse(app.metric)
