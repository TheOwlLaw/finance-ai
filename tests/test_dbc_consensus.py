from unittest import TestCase
from analysis.dbc_consensus import choices, schedules


class ConsensusTests(TestCase):
    def test_needs_all_three_and_only_overrides_dbc(self):
        self.assertEqual(choices("DBC",-1,-1,-1),("DBC","SPY","SPY"))
        for vals in [(0,-1,-1),(-1,0,-1),(-1,-1,0)]:
            self.assertEqual(choices("DBC",*vals)[2],"DBC")
        for leader in (None,"QQQ","SPY"):
            self.assertEqual(choices(leader,-1,-1,-1),(leader,)*3)

    def test_same_schedule_passive_reference_and_full_windows(self):
        days = list(range(41))
        prices = {s:{d:dict(o=100,c=102 if s=="DBC" else 100) for d in days}
                  for s in ("DBC","SPY")}
        decisions = dict.fromkeys(days,("DBC","SPY","SPY"))
        results = list(schedules(days,prices,decisions,10))
        self.assertEqual(len(results),21)
        for momentum,volume,spy in results:
            self.assertAlmostEqual(momentum,-2*.999/1.001)
            self.assertEqual((volume,spy),(0,0))
