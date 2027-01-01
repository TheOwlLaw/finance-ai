from unittest import TestCase
from analysis.chip_rotation import daily, targets, score, summarize


class ChipRotation(TestCase):
    def setUp(self):
        prices = {s:[dict(t="2026-12-29T15:00Z",o=100,c=p)] for s,p in (("SOXX",105),("SPY",100))}
        self.call = dict(day=dict(date="2026-12-30",open="09:30",close="16:00"),
                         registered="2026-12-30T14:00Z",baseline=prices,days=["2026-12-29"],group="headline")
        self.now = daily.parse_timestamp("2026-12-30T21:16Z")
        self.record = dict(pin=daily.digest(self.call),checked=self.now.isoformat(),quotes=[
            {s:dict(time="2026-12-30T14:34:59Z",bid=99.99,ask=100) for s in prices},
            {s:dict(time="2026-12-30T20:59:54Z",bid=p,ask=p+.01) for s,p in (("SOXX",98),("SPY",100))}])

    def test_switch_and_costs(self):
        self.assertEqual(targets(self.call),("SPY","SOXX"))
        self.assertEqual(targets(dict(self.call,group="no hit")),("SOXX","SOXX"))
        row = score(self.call,self.record,self.now)
        self.assertEqual(row["strategy"],row["spy"])
        self.assertAlmostEqual(row["trend"],.98*9990/10010)
        self.assertAlmostEqual(summarize([row,row])["strategy"],100*((9990/10010)**2-1))
        self.assertIsNone(summarize([]))

    def test_bad_evidence(self):
        with self.assertRaises(ValueError):
            score(dict(self.call,group="no hit"),self.record,self.now)
        with self.assertRaises(ValueError):
            score(self.call,self.record,self.now-daily.timedelta(seconds=1))
        self.record["quotes"][0]["SPY"]["time"]="2026-12-30T14:34:50Z"
        with self.assertRaises(ValueError):
            score(self.call,self.record,self.now)
