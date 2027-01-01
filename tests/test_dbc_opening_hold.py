from unittest import TestCase

from analysis.dbc_opening_hold import first, gap, timed, describe


class OpeningHoldTests(TestCase):
    def test_exit_open_can_be_reused(self):
        rows = [dict(entry=a, exit_day=b) for a,b in [("a","c"),("b","d"),("c","e")]]
        self.assertEqual(list(first(rows)), [rows[0], rows[2]])

    def test_costs_on_both_legs(self):
        row = dict(moves={"DBC":1.1, "SPY":1.05})
        self.assertAlmostEqual(gap(row, 10), 5*9990/10010)
        self.assertLess(gap(row, 30), gap(row, 10))
        self.assertEqual(describe([row], 10)["wins"], 1)

    def test_synchronized_entry_and_exit(self):
        row = dict(entry="a", exit_day="b", moves={"DBC":1.1, "SPY":1.05})
        changes = {"a":{"DBC":{5:1.1}, "SPY":{5:1}},
                   "b":{"DBC":{5:1}, "SPY":{5:1.02}}}
        result, = timed([row], changes, 5)
        self.assertEqual(result["moves"]["DBC"], 1)
        self.assertAlmostEqual(result["moves"]["SPY"], 1.05*1.02)
        self.assertEqual(row["moves"]["DBC"], 1.1)
        with self.assertRaises(KeyError):
            list(timed([row], changes, 6))
