import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from analysis import defense_baseline as d
from analysis.defense_forward import PLAN


class Baseline(unittest.TestCase):
    def test_future_and_short(self):
        for date,close in [("2026-12-29","16:00"),("2026-12-24","13:00")]:
            with self.assertRaises(ValueError):
                d.times(dict(date=date,open="09:30",close=close))

    def test_clock(self):
        a,b = d.times(dict(date="2026-10-28",open="09:30",close="16:00"))
        self.assertEqual(a,d.n.parse_timestamp("2026-10-28T13:35Z"))
        self.assertEqual(b-a,375*d.n.MIN)

    def test_unpaired(self):
        r = d.inspect(None,None,dict(first={},last={}))
        summary = d.summarize([r])
        self.assertEqual(summary["paired"],0)
        self.assertNotIn("spy",summary)

    def test_averages(self):
        r = d.summarize([dict(status="measured",won=True,spy=2,industrials=1),
                         dict(status="unpaired"),dict(status="measured",won=False,spy=-1,industrials=1)])
        self.assertEqual((r["total"],r["paired"],r["wins"]),(3,2,1))
        self.assertEqual(r["spy"]["avg"],.5)
        self.assertEqual(r["spy"]["omit_best"],-1)

    def test_forward_exclusions(self):
        statuses = ["no qualifying report","cooldown","no qualifying report","missed","measured"]
        rows = [dict(session=day["date"],status=status) for day,status in zip(PLAN["days"],statuses)]
        with TemporaryDirectory() as tmp, patch.object(d.n,"utc_now",return_value=d.n.parse_timestamp("2027-02-01T00:00Z")):
            self.assertEqual(d.controls(Path(tmp),rows)["total"],1)
