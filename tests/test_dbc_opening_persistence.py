from unittest import TestCase
from analysis.dbc_opening_persistence import MIN, stamp, session, contrast


class PersistenceTests(TestCase):
    def setUp(self):
        self.day = dict(date="2026-12-29",open="09:30",close="16:00")
        self.start = stamp(self.day,"open")
        self.bars = {s:{self.start+i*MIN:{"o":100} for i in (1,2,3,5,21,22,23,60,380)}
                     for s in ("DBC","SPY")}
        self.bars["DBC"][self.start+21*MIN]["o"] = 103
        self.bars["SPY"][self.start+380*MIN]["o"] = 102

    def test_missing_exact_and_matched_average(self):
        self.assertIsNone(session(self.bars,self.day)[0])
        x,y = session(self.bars,self.day,True)
        self.assertAlmostEqual(x,1)
        self.assertAlmostEqual(y,-2)
        del self.bars["SPY"][self.start+3*MIN]
        self.assertIsNone(session(self.bars,self.day,True)[0])

    def test_missing_outcome_does_not_change_signal(self):
        del self.bars["DBC"][self.start+60*MIN]
        x,y = session(self.bars,self.day,True)
        self.assertAlmostEqual(x,1)
        self.assertIsNone(y)
        self.assertEqual(contrast([(1,3),(-1,1),(0,9),(None,8),(1,None)]),2)
