from unittest import TestCase
from analysis.session_sources import schedules,isolated,evaluate


class SessionSources(TestCase):
    def test_only_requested_winner_is_restored(self):
        picks = {0:("DBC",True),21:("TLT",True),42:("DBC",False)}
        base,full,variants = schedules(list(range(63)),picks)
        self.assertEqual(base[0],("DBC",False))
        self.assertEqual(full[0],("SPY",False))
        self.assertEqual(variants["DBC"],{0:base[0],21:full[21],42:base[42]})
        self.assertEqual(variants["TLT"][0],full[0])

    def test_complete_disjoint_blocks_and_costs(self):
        grid = list(range(188))
        picks = {d:("DBC",True) for d in grid}
        bars = {s:{d:dict(o=100,c=p) for d in grid} for s,p in (("DBC",99),("SPY",100))}
        self.assertEqual(isolated(grid,bars,picks,"DBC",10),(2,2,.998))
        result = evaluate(grid,bars,picks,["DBC"],10)
        self.assertEqual(result["all"][1:3],(.998,0))
        self.assertEqual(result["DBC"][1:4],(0,-.998,.998))
