from unittest import TestCase
from streamlit.testing.v1 import AppTest


class GapPanelTests(TestCase):
    def test_fill_effect_and_missing_quote(self):
        app = AppTest.from_string("""
import streamlit as st
from finance_ai.control_ui import gap_panel
orders = [dict(leg=leg, side="buy", filled_qty=1, filled_avg_price=price,
               fill_comparison=dict(bid=99, ask=101))
          for leg, price in (("strategy",100.25), ("control",100))]
if st.checkbox("Missing"):
    orders[0].pop("fill_comparison")
report = dict(comparison_status="measured", excess_return=-.001,
              books={o["leg"]: dict(modeled_cost=.1) for o in orders},
              entry_comparison=dict(initial_gap=-.002, later_gap=.001))
gap_panel(dict(report=report, orders=orders, plan=dict(initial_cash_each_leg=100)))
""", default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value["Percentage points"].tolist(),
                         ["+0.1500", "-0.2500", "+0.0000", "-0.1000"])
        self.assertIn("+0.1000 pp", app.caption[0].value)
        app.checkbox[0].check().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.dataframe)
        self.assertIn("missing", app.caption[-1].value)
