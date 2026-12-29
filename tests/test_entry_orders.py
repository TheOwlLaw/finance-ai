import unittest
from finance_ai.entry_report import awaiting_entry, order_note


class EntryOrders(unittest.TestCase):
    def test_history(self):
        last = dict(session="2026-12-28", orders=0, orders_with_fills=0,
                    target="no decision", window_marks=0)
        self.assertTrue(awaiting_entry([]))
        self.assertIn(last["session"], order_note([], [last])[1])
        self.assertIsNone(order_note([], [dict(last, target="Cash")]))
        self.assertIsNone(order_note([], [dict(last, orders=1)]))

    def test_pending(self):
        orders = [dict(status="planned", filled_qty=0),
                  dict(status="partially_filled", filled_qty="0.5")]
        self.assertFalse(awaiting_entry(orders))
        note = order_note(orders, [{}])[1]
        for phrase in ("1 planned", "1 awaiting", "1 with recorded fills"):
            self.assertIn(phrase, note)

    def test_closed(self):
        orders = [dict(status="canceled", filled_qty=0)]
        self.assertTrue(awaiting_entry(orders))
        self.assertIn("without a fill", order_note(orders, [])[1])
        orders[0]["filled_qty"] = 1
        self.assertFalse(awaiting_entry(orders))
        self.assertIsNone(order_note(orders, []))
        self.assertIsNone(order_note([], []))
