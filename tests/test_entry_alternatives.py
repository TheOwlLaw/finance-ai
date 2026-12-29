from datetime import timedelta
from unittest import TestCase
from analysis.entry_alternatives import START, END, compare, ranking


class EntryAlternatives(TestCase):
    def setUp(self):
        def point(t,p):
            return dict(t=(t-timedelta(seconds=1)).isoformat(),bp=p,ap=p,bs=1,**{"as":1})
        self.ranks = [("DBC",5),("SPY",2)]
        self.raw = {"first":dict(DBC=point(START,100),SPY=point(START,100)),
                    "last":dict(DBC=point(END,101),SPY=point(END,102))}

    def test_symmetric_fees(self):
        fund,spy = compare(self.ranks,self.raw,.001)
        self.assertEqual(fund["2h vs SPY (pp)"],-.998)
        self.assertEqual(spy["2h vs SPY (pp)"],0)

    def test_bad_benchmark_excludes_all(self):
        del self.raw["last"]["SPY"]
        self.assertTrue(all(r["2h vs SPY (pp)"] is None for r in compare(self.ranks,self.raw,.001)))

    def test_changed_evidence(self):
        with self.assertRaises(ValueError):
            ranking(dict(required_sessions=[]),dict(strategy=dict(symbols=[])))
