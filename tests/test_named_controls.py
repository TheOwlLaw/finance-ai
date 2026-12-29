import unittest
from unittest.mock import patch
from analysis import named_controls as c


class TestNamedControls(unittest.TestCase):
    day = dict(date="2026-12-28",open="09:30",close="16:00")

    def test_clock(self):
        a,b = c.times(self.day)
        self.assertEqual(a,c.ENTRY-1440*c.n.MIN)
        self.assertEqual(b,c.END-1440*c.n.MIN)

    def test_short_and_future(self):
        for day in (dict(self.day,close="13:00"),dict(self.day,date="2026-12-29")):
            with self.assertRaises(ValueError):
                c.times(day)

    def test_no_substitution(self):
        outputs = [dict(entered=k,gap_pp=v) for k,v in [(1,5),(2,1),(1,0)]]
        with patch.object(c.n,"replay",side_effect=outputs):
            self.assertEqual(c.score(self.day,{}),dict(primary=None,gross=None,alternate=1,tech=0))

    def test_matched_only(self):
        rows = [dict(primary=x,gross=x,alternate=y,tech=z) for x,y,z in
                [(None,100,100),(-1,None,0),(3,2,None)]]
        r = c.summarize(rows,0)
        self.assertEqual((r["paired"],r["wins"],r["lower"],r["above_mean_pp"]),(2,1,1,-1))
        self.assertEqual(r["alternate"],dict(count=1,difference=1))
        self.assertEqual(r["tech"],dict(count=1,difference=-1))
        self.assertEqual(r["omit_best"],-1)
