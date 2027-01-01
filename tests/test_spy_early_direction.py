from unittest import TestCase
from analysis.spy_early_direction import MIN,stamp,flag,replay


class DirectionTests(TestCase):
    def test_sign_threshold_and_cutoff(self):
        prior = dict(date="2026-12-24",close="13:00")
        day = dict(date="2026-12-28",open="09:30")
        t = stamp(day,"open")-201*MIN
        spy = {stamp(prior,"close")-MIN:dict(c=100),t+MIN:dict(c=101)}
        self.assertIsNone(flag(spy,prior,day))
        spy[t] = dict(c=99.8)
        self.assertTrue(flag(spy,prior,day))
        self.assertIsNone(flag(spy,prior,day,True))
        spy[t] = dict(c=100.5)
        self.assertFalse(flag(spy,prior,day,True))

    def test_missing_carries_position_and_costs_only_on_switch(self):
        rows = [(None,dict(DBC=90,SPY=100)),(True,dict(DBC=100,SPY=110)),
                (None,dict(DBC=80,SPY=120)),(False,dict(DBC=120,SPY=125))]
        result = replay(rows,dict(DBC=123,SPY=130),10)
        f = 9990/10010
        self.assertEqual(result["weak"][1],3)
        self.assertAlmostEqual(result["weak"][0],100*(1.1*1.2*130/125*f**3-1.3*f))
        self.assertAlmostEqual(result["strong"][0],100*(1.25*123/120*f**2-1.3*f))
        self.assertAlmostEqual(result["DBC"][0],100*(123/90-1.3)*f)
