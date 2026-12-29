from unittest import TestCase
from analysis.dbc_premarket import signal, index, stamp, MIN, FUNDS


class PremarketTests(TestCase):
    def setUp(self):
        self.prev = dict(date="2026-12-24",close="13:00")
        self.day = dict(date="2026-12-28",open="09:30")
        self.open = stamp(self.day,"open")
        t = stamp(self.prev,"close")-MIN
        self.bars = {s:{t:dict(c=100)} for s in FUNDS}

    def test_no_stale_or_future_fill(self):
        for offset in (31,20):
            for s in FUNDS:
                self.bars[s][self.open-offset*MIN] = dict(c=130)
        self.bars["DBC"][self.open-21*MIN] = dict(c=102)
        self.bars["SPY"][self.open-22*MIN] = dict(c=101)
        self.assertIsNone(signal(self.bars,self.prev,self.day))
        for i,s in enumerate(FUNDS):
            self.bars[s][self.open-30*MIN] = dict(c=100+i)
        self.assertAlmostEqual(signal(self.bars,self.prev,self.day),-1)
        self.bars["SPY"][self.open-21*MIN] = dict(c=99)
        self.assertAlmostEqual(signal(self.bars,self.prev,self.day),3)

    def test_invalid_print(self):
        for s in FUNDS:
            self.bars[s][self.open-21*MIN] = dict(c=0)
        with self.assertRaises(ValueError):
            signal(self.bars,self.prev,self.day)
        with self.assertRaises(ValueError):
            index({s:[dict(t=self.open.isoformat())]*2 for s in FUNDS})
