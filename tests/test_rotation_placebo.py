from unittest import TestCase
from analysis.rotation_placebo import wealth,compare,simulate


class TimingTests(TestCase):
    def setUp(self):
        self.days = list(range(8))
        self.bars = {s:{i:dict(o=100+n*i,c=101+n*i) for i in self.days}
                     for n,s in enumerate(("SPY","QQQ","DBC"),1)}

    def test_rotations_match_daily_accounting(self):
        labels = ["QQQ","QQQ",None,"DBC"]
        for i in range(4):
            shifted = labels[i:]+labels[:i]
            schedule = {j*2:(s,False) for j,s in enumerate(shifted)}
            book = simulate(self.days,self.bars,schedule,30)["base"]
            self.assertAlmostEqual(wealth(self.days,self.bars,shifted,2,30),1+book["net"])

    def test_constant_position_ties_and_trims_partial_period(self):
        picks = {i:("SPY",False) for i in self.days}
        row = compare(self.days[:-1],self.bars,picks,2,10)
        self.assertEqual(row,compare(self.days[:-2],self.bars,picks,2,10))
        self.assertEqual(row["shifts_beaten"],0)
        self.assertAlmostEqual(row["vs_spy"],0)
        self.assertAlmostEqual(row["vs_shift"],0)

    def test_reject_partial_period(self):
        with self.assertRaises(ValueError):
            wealth(self.days,self.bars,["SPY"],3,10)
