import unittest
from analysis.statement_replay import windows, score, MIN


class Replay(unittest.TestCase):
    def setUp(self):
        self.cal = [dict(date="2026-12-"+d,open="09:30",close="16:00") for d in ("29","30")]

    def rows(self,*times):
        return list(windows([{"Ticker":"BAC","First saved (UTC)":"2026-12-29 "+t}
                             for t in times],self.cal))

    def test_local_time_and_deduplication(self):
        rows = self.rows("14:45:00","14:25:01","20:00:00")
        self.assertEqual([t.strftime("%d %H:%M %z") for _,t,u in rows],
                         ["29 09:41 -0500","30 09:35 -0500"])

    def test_cost_symmetry_and_missing_exit(self):
        _,t,u = self.rows("13:00:00")[0]
        def sample(v):
            q = {"t":(v-MIN/60).isoformat(),"bp":100,"ap":100.01,"bs":1,"as":1}
            return {"BAC":q,"SPY":q}
        a,b = sample(t),sample(u)
        result = score("BAC",(t,u),(a,b))
        self.assertEqual(result["Gap (pp)"],0)
        self.assertLess(result["Stock (%)"],-.2)
        del b["BAC"]
        self.assertEqual(score("BAC",(t,u),(a,b))["Status"],"Exit unavailable")
