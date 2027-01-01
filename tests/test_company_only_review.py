from unittest import TestCase
from analysis.company_only_review import candidates, grid, score


class CompanyOnlyReviewTests(TestCase):
    row = dict(observed="2026-12-23T15:00:00Z", published="2026-12-23T14:30:00Z",
               company="The Example Inc.")

    def test_no_future_ticker_or_repeated_name(self):
        later = dict(self.row, observed="2026-12-23T15:01:00Z")
        rows = list(candidates([later,self.row], [dict(later,symbol="EX")], {"example":{"EX"}}))
        self.assertEqual(rows[0][2], "candidate")
        self.assertEqual(rows[1][2], "prior or simultaneous coverage")
        self.assertEqual(list(candidates([self.row], [], {"example":{"A","B"}}))[0][1], None)
        self.assertFalse(list(candidates([dict(self.row,observed="2027-01-01T15:00Z")], [], {})))

    def test_entry_after_receipt_and_early_close(self):
        day = dict(date="2026-12-23", open="09:30", close="13:00")
        start, end = grid(self.row,day)
        self.assertEqual((end-start).total_seconds(),174*60)
        self.assertIsNone(grid(dict(self.row,observed="2026-12-23T17:54:00Z"),day))
        self.assertIsNone(grid(dict(self.row,published="2026-12-23T15:01:00Z"),day))

    def test_ask_to_bid_with_costs(self):
        points = [dict(EX=dict(ask=100), SPY=dict(ask=50)),
                  dict(EX=dict(bid=102), SPY=dict(bid=50))]
        self.assertAlmostEqual(score("EX",points),2*.999/1.001)
