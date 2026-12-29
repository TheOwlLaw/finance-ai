import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from finance_ai.afternoon_breadth import store, digest
from finance_ai.impact_ui import read_sessions, summary
from finance_ai.timeutils import parse_timestamp


class ImpactDashboardTests(unittest.TestCase):
    def test_matched_results_only_after_delay(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            call = dict(day=dict(date="2026-12-29",open="09:30",close="16:00"),
                        registered="2026-12-29T13:00Z",rows=[["SPY",3600,1,.01,.02,10]])
            store(folder/"2026-12-29.json", call)
            now = parse_timestamp("2026-12-29T21:16Z")
            self.assertIsNone(read_sessions(folder,now)[0]["2026-12-29"][1])
            result = dict(pin=digest(call),outcomes=[.02],report={})
            store(folder/"2026-12-29-result.json",result)
            self.assertTrue(read_sessions(folder,parse_timestamp("2026-12-29T21:15Z"))[1])
            self.assertEqual(read_sessions(folder,now)[1],[])
            call["registered"]="2026-12-29T13:01Z"
            store(folder/"changed.json",call)
            (folder/"changed.json").replace(folder/"2026-12-29.json")
            self.assertEqual(read_sessions(folder,now),({},["2026-12-29"]))

    def test_equal_daily_weight(self):
        def sample(n,error):
            return None,dict(report={"SPY/3600/event":dict(count=n,median_mae_bp=error,comparator_mae_bp=4)})
        sessions = {"a":sample(1,2),"b":sample(99,8),"c":(None,None)}
        row, = summary(sessions,"SPY",3600)
        self.assertEqual(row["Median error (bp)"],5)
        self.assertEqual(row["Windows"],100)
        self.assertEqual(summary(sessions,"SPY",14400),[])
