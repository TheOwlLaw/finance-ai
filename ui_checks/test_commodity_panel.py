import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class CommodityPanelTests(unittest.TestCase):
    def render(self, **changes):
        data = dict(start="2026-12-21", end="2027-03-23", initial="DBC",
                    completed=0, total=63, status="waiting")
        data.update(changes)
        with patch("finance_ai.trial_ui.commodity_snapshot", return_value=data):
            app = AppTest.from_string("from finance_ai.trial_ui import commodity_panel\ncommodity_panel('.')").run(timeout=60)
        self.assertFalse(app.exception)
        return app

    def test_pending_and_missing(self):
        self.assertIn("first session", self.render().info[0].value)
        app = self.render(missing_since="2026-12-21")
        self.assertIn("2026-12-21", app.warning[0].value)
        self.assertFalse(app.dataframe)

    def test_missing_deadline(self):
        app = self.render(missing_since="2026-12-21",
                          collection=dict(before="2026-12-22 09:30", overdue=True))
        self.assertIn("09:30 ET", app.error[0].value)

    def test_late_results(self):
        scores = {fee:dict(challenger=.025, rotation=.01, spy=.02) for fee in ("10","30")}
        app = self.render(completed=63, through="2027-03-23", scores=scores,
                          status="complete", passed=False, late_inputs=["2026-12-22"],
                          late_reviews={"rotation": [], "challenger": []})
        self.assertTrue(any("0 scheduled commodity decisions" in c.value for c in app.caption))
        self.assertIn("Ineligible", app.warning[0].value)
        self.assertEqual(app.dataframe[0].value["Switch vs SPY"].tolist(), ["+0.50 pp"]*2)
        self.assertIn("did not meet", app.markdown[-1].value)

    def test_review_matches_visible_period(self):
        scores = {fee:dict(challenger=.025, rotation=.01, spy=.02) for fee in ("10","30")}
        rows = [dict(session="2026-12-18"), dict(session="2026-12-21",returns=False)]
        with patch("analysis.commodity_replay.audit",return_value=rows) as audit:
            self.render()
            audit.assert_not_called()
            app = self.render(completed=1, through="2026-12-21", scores=scores)
            self.assertEqual(len(app.dataframe),2)
            self.assertIn("could not be reproduced",app.warning[0].value)
            shifted = self.render(completed=1, through="2026-12-22", scores=scores)
            self.assertEqual(len(shifted.dataframe),1)
            self.assertTrue(any("return check unavailable" in c.value for c in shifted.caption))
