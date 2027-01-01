from unittest import TestCase
from analysis.insider_overnight import compare, evaluate


class ExposureTests(TestCase):
    def test_gap_and_round_trips(self):
        stock = {1:dict(o=100,c=110),2:dict(o=121,c=121)}
        spy = {d:dict(o=100,c=100) for d in stock}
        f = 9990/10010
        hold, day, change, matched, night = compare([1,2],stock,spy,10)
        self.assertAlmostEqual(hold,1.21*f-1)
        self.assertAlmostEqual(day,1.1*f*f-1)
        self.assertAlmostEqual(night,1.1*f-1)
        self.assertAlmostEqual(change,day-hold)
        self.assertEqual(day,matched)

    def test_entry_after_filing_duplicates_and_missing(self):
        spy = {d:dict(o=100,c=100) for d in range(4)}
        row = dict(filing_date=0,entry_session=1,symbol="A")
        prices = dict(SPY=spy,A=spy,B={1:spy[1],3:spy[3]})
        n, groups = evaluate([row,row,dict(row,symbol="B")],prices,3,0)
        self.assertEqual((n,len(groups)),(1,1))
        with self.assertRaises(ValueError):
            evaluate([dict(row,entry_session=0)],prices,3,0)
