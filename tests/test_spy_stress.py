from unittest import TestCase
from unittest.mock import patch
from analysis.spy_stress import stress, conditions, dbc_events


class StressTests(TestCase):
    def test_flat_and_shock(self):
        self.assertEqual(stress([100]*127), (False, False))
        self.assertEqual(stress([100]*126+[90]), (True, True))
        with self.assertRaises(ValueError):
            stress([100]*126)

    def test_excludes_entry_close(self):
        days = list(range(128))
        bars = {"SPY": {d:{"c":100 if d < 127 else 50} for d in days}}
        with patch("analysis.spy_stress.calls", return_value=[(127, ("DBC", False))]):
            self.assertEqual(dict(conditions(days,bars,{}))[127], ("DBC",False,False,False))

    def test_no_overlap_or_partial_hold(self):
        days = list(range(62))
        bars = {s:{d:{"o":100,"c":price} for d in days} for s,price in (("DBC",101),("SPY",100))}
        picks = dict.fromkeys(days, ("DBC", True))
        self.assertEqual(list(dbc_events(days,bars,picks)), [(0,.998),(21,.998)])
