from datetime import datetime, timedelta
from unittest import TestCase
from analysis.filing_window import first_asks, NAMES, NY


class WindowTests(TestCase):
    def test_spy_delay_keeps_first_failure_and_unobservable_cost(self):
        from analysis.filing_delay import replay
        self.points[0]["DAL"] = {"error": "missing"}
        self.points[2]["DAL"]["bid"] = 98
        for point in self.points:
            point["JETS"] = {"error": "missing"}
            point["FMAO"] = {"error": "missing"}
            point["DRI"]["bid"] = 98
        self.points[-1]["DRI"]["bid"] = 99.99
        rows = replay(self.points, self.opening)
        self.assertEqual(rows["DAL"], dict(minute=36, full_minute=None,
                                           vs_0935_bp=None, next_check="failed"))
        self.assertEqual(rows["CLNE + FMAO"]["next_check"], "no entry")
        self.assertEqual(rows["DRI"]["next_check"], "outside window")

    def test_delay_relative_to_spy(self):
        from analysis.filing_delay import replay
        self.points[0]["DAL"]["bid"] = 99
        self.points[1]["SPY"].update(bid=100.09, ask=100.1)
        row = replay(self.points, self.opening)["DAL"]
        self.assertEqual(row["vs_0935_bp"], -10)
        self.assertEqual(row["next_bp"], 9.99)
        self.points[0] = None
        with self.assertRaises(ValueError):
            replay(self.points, self.opening)

    def setUp(self):
        self.opening = datetime(2026,12,14,9,30,tzinfo=NY)
        self.points = []
        for i in range(10):
            when = self.opening + timedelta(minutes=i+5,seconds=-1)
            self.points.append({s:dict(bid=99.99,ask=100,time=when.isoformat()) for s in NAMES+["SPY"]})

    def test_simultaneous_eligibility(self):
        self.points[0]["JETS"] = {"error":"missing"}
        self.points[1]["DAL"]["bid"] = 99
        self.points[2]["DAL"].update(bid=100.09,ask=100.10)
        for q in self.points:
            q["WGO"]["bid"] = 98
        rows, counts = first_asks(self.points,self.opening)
        self.assertEqual(rows["JETS"],dict(minute=37,eligible_count=8,relative_ask_change_bp=10))
        self.assertEqual(counts["DRI"],10)
        self.assertNotIn("XLY",rows)

    def test_partial_grid_and_late_sample(self):
        with self.assertRaises(ValueError):
            first_asks(self.points[:-1],self.opening)
        self.points[0]["SPY"]["time"] = self.points[1]["SPY"]["time"]
        with self.assertRaises(ValueError):
            first_asks(self.points,self.opening)

    def test_no_change_estimate_without_reference(self):
        self.points[0]["SPY"] = {"error":"missing"}
        rows, _ = first_asks(self.points,self.opening)
        self.assertTrue(all(r == dict(minute=36,eligible_count=9) for r in rows.values()))
