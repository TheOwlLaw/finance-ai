from unittest import TestCase
from analysis.spy_early_risk import stamp, MIN, feature, evaluate, forecast


class EarlyRisk(TestCase):
    def test_no_later_print(self):
        a,b = dict(date="2026-12-28",close="16:00"),dict(date="2026-12-29",open="09:30")
        t = stamp(b,"open")
        spy = {stamp(a,"close")-MIN:dict(c=100),t-200*MIN:dict(c=110)}
        self.assertIsNone(feature(spy,a,b))
        spy[t-210*MIN] = dict(c=99.5)
        self.assertTrue(feature(spy,a,b))
        spy[t-201*MIN] = dict(c=100)
        self.assertFalse(feature(spy,a,b))

    def test_unseen_group_defaults_to_baseline(self):
        self.assertEqual(forecast([("a",False,True)],True),(2/3,2/3))

    def test_block_is_frozen(self):
        past = [(str(i),True,True) for i in range(50)]
        scores = list(evaluate([("past",past),("later",[("b",False,False),("c",False,True)])]))
        self.assertEqual(scores,[("later",2,0)])
        with self.assertRaises(ValueError):
            list(evaluate([("past",past),("repeat",past)]))
